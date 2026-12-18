import io
import csv
import hmac
import json
import re
import secrets
from math import isfinite
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from functools import wraps

from flask import (
    Blueprint, render_template, request, redirect, url_for, flash,
    Response, abort, session, current_app
)
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import String, and_, cast, func, or_
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment

from .extensions import db
from .models import User, Farmer, Farm, Season, FarmRecord, InputCost, Notification, UserPreference, SystemSetting
from .services.analytics_service import build_season_summary, build_analytics
from .services.chart_service import (
    make_trend_chart,
    make_farm_chart,
    make_variety_chart,
)


def register_blueprints(app):
    from .api import api as api_blueprint

    for bp in [auth, main, farmers, farms, seasons, records, analytics, reports, notifications, settings, api_blueprint]:
        app.register_blueprint(bp)

    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template("500.html"), 500

    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config.setdefault(
        "SESSION_COOKIE_SECURE",
        str(app.config.get("ENVIRONMENT", "")).lower() == "production"
    )

    @app.before_request
    def enforce_session_generation():
        if not current_user.is_authenticated:
            return None
        if session.get("_session_generation") != app.config["SESSION_GENERATION"]:
            logout_user()
            session.clear()
            session["_session_generation_invalidated"] = True
            return redirect(url_for("auth.login"))
        return None

    def system_setting_values():
        saved = {
            item.key: item.value
            for item in SystemSetting.query.all()
        }
        defaults = {
            "app_name": "PalayTrack",
            "organization_name": "",
            "office_address": "",
            "contact_email": "",
            "contact_phone": "",
            "date_format": "YYYY-MM-DD",
            "timezone": "Asia/Manila",
            "default_crop_year": str(datetime.now().year),
            "announcement": ""
        }
        return {**defaults, **saved}

    def format_configured_date(value):
        if not value:
            return ""
        if isinstance(value, datetime):
            date_value = value.date()
        else:
            date_value = value
        settings = system_setting_values()
        date_format = settings["date_format"]
        if date_format == "MM/DD/YYYY":
            return date_value.strftime("%m/%d/%Y")
        if date_format == "DD/MM/YYYY":
            return date_value.strftime("%d/%m/%Y")
        return date_value.strftime("%Y-%m-%d")

    def format_configured_datetime(value):
        if not value:
            return ""
        settings = system_setting_values()
        timezone_name = settings["timezone"]
        try:
            timezone = ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError:
            timezone = ZoneInfo("UTC")
        if value.tzinfo is None:
            value = value.replace(tzinfo=ZoneInfo("UTC"))
        return format_configured_date(value.astimezone(timezone)) + " " + value.astimezone(timezone).strftime("%I:%M %p")

    app.jinja_env.filters["palay_date"] = format_configured_date
    app.jinja_env.filters["palay_datetime"] = format_configured_datetime

    @app.context_processor
    def inject_system_settings():
        values = system_setting_values()
        preference = None
        if current_user.is_authenticated:
            preference = UserPreference.query.filter_by(user_id=current_user.id).first()
        return {
            "system_settings": values,
            "system_announcement": values["announcement"].strip(),
            "personal_theme": preference.theme if preference else "light",
            "compact_sidebar": bool(preference.compact_sidebar) if preference else False,
        }

    def get_csrf_token():
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    @app.context_processor
    def inject_csrf():
        return {"csrf_token": get_csrf_token}

    @app.before_request
    def validate_csrf():
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None
        supplied = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
        if not supplied or not hmac.compare_digest(supplied, get_csrf_token()):
            abort(400)
        return None

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()"
        )
        return response


auth = Blueprint("auth", __name__)
main = Blueprint("main", __name__)
farmers = Blueprint("farmers", __name__, url_prefix="/farmers")
farms = Blueprint("farms", __name__, url_prefix="/farms")
seasons = Blueprint("seasons", __name__, url_prefix="/seasons")
records = Blueprint("records", __name__, url_prefix="/records")
analytics = Blueprint("analytics", __name__, url_prefix="/analytics")
reports = Blueprint("reports", __name__, url_prefix="/reports")
notifications = Blueprint("notifications", __name__, url_prefix="/notifications")
settings = Blueprint("settings", __name__, url_prefix="/settings")


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def visible_farms_query():
    query = Farm.query
    if current_user.role == "farm_owner":
        query = query.filter_by(farmer_id=current_user.farmer_id)
    return query


def visible_records_query():
    query = FarmRecord.query
    if current_user.role == "farm_owner":
        query = query.join(Farm).filter(
            Farm.farmer_id == current_user.farmer_id
        )
    return query


def visible_notifications_query():
    query = Notification.query
    if current_user.role == "administrator":
        return query
    if current_user.role == "staff":
        return query.filter(or_(
            Notification.target_user_id == current_user.id,
            Notification.target_role == "staff",
            and_(
                Notification.target_user_id.is_(None),
                Notification.target_role.is_(None),
                Notification.farm_id.is_(None),
            )
        ))
    if current_user.role == "farm_owner":
        if not current_user.farmer_id:
            return query.filter(
                Notification.target_user_id == current_user.id
            )
        farm_ids = db.session.query(Farm.id).filter(
            Farm.farmer_id == current_user.farmer_id
        )
        return query.filter(or_(
            Notification.target_user_id == current_user.id,
            Notification.farm_id.in_(farm_ids),
            and_(
                Notification.target_role == "farm_owner",
                Notification.farm_id.is_(None),
            ),
            and_(
                Notification.target_user_id.is_(None),
                Notification.target_role.is_(None),
                Notification.farm_id.is_(None),
            )
        ))
    return query.filter(Notification.target_user_id == current_user.id)


@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()

        if user and user.is_active and user.check_password(password):
            login_user(user)
            session["_session_generation"] = current_app.config["SESSION_GENERATION"]
            return redirect(url_for("main.dashboard"))

        flash("Invalid username or password, or account is inactive.", "danger")

    return render_template("login.html")


@auth.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("auth.login"))


@main.route("/")
@login_required
def dashboard():
    farms_query = visible_farms_query()
    records_query = visible_records_query()

    total_harvest = records_query.with_entities(
        func.coalesce(func.sum(FarmRecord.harvested_kg), 0)
    ).scalar() or 0

    total_area = farms_query.with_entities(
        func.coalesce(func.sum(Farm.area_hectares), 0)
    ).scalar() or 0

    cost_query = db.session.query(
        func.coalesce(func.sum(InputCost.amount), 0)
    ).join(FarmRecord, InputCost.record_id == FarmRecord.id)

    if current_user.role == "farm_owner":
        cost_query = cost_query.join(
            Farm, FarmRecord.farm_id == Farm.id
        ).filter(Farm.farmer_id == current_user.farmer_id)

    total_cost = cost_query.scalar() or 0
    production_farm_ids = {
        row[0]
        for row in records_query.with_entities(
            FarmRecord.farm_id
        ).distinct().all()
    }
    production_area = 0
    if production_farm_ids:
        production_area = farms_query.filter(
            Farm.id.in_(production_farm_ids)
        ).with_entities(
            func.coalesce(func.sum(Farm.area_hectares), 0)
        ).scalar() or 0
    avg_yield = total_harvest / production_area if production_area else 0
    recent = records_query.order_by(
        FarmRecord.id.desc()
    ).limit(6).all()

    if current_user.role == "farm_owner":
        farmer_count = 1 if (
            current_user.farmer_id
            and db.session.get(Farmer, current_user.farmer_id)
        ) else 0
        farm_count = farms_query.count()
        season_count = records_query.with_entities(
            func.count(func.distinct(FarmRecord.season_id))
        ).scalar() or 0
    else:
        farmer_count = Farmer.query.count()
        farm_count = Farm.query.count()
        season_count = Season.query.count()

    return render_template(
        "dashboard.html",
        farmer_count=farmer_count,
        farm_count=farm_count,
        season_count=season_count,
        total_area=production_area,
        total_harvest=total_harvest,
        total_cost=total_cost,
        avg_yield=avg_yield,
        recent=recent
    )


@main.route("/architecture")
@login_required
def architecture():
    return render_template("architecture.html")


@farmers.route("/")
@login_required
def farmer_list():
    if current_user.role == "farm_owner":
        farmer_items = Farmer.query.filter_by(
            id=current_user.farmer_id
        ).all()
    else:
        farmer_items = Farmer.query.order_by(
            Farmer.full_name
        ).all()

    return render_template("farmers.html", farmers=farmer_items)


@farmers.route("/add", methods=["POST"])
@roles_required("administrator")
def farmer_add():
    name = request.form.get("full_name", "").strip()

    if not name:
        flash("Farmer name is required.", "danger")
    else:
        db.session.add(Farmer(
            full_name=name,
            phone=request.form.get("phone"),
            address=request.form.get("address")
        ))
        db.session.commit()
        flash("Farmer added.", "success")

    return redirect(url_for("farmers.farmer_list"))


@farmers.route("/<int:item_id>/delete", methods=["POST"])
@roles_required("administrator")
def farmer_delete(item_id):
    item = Farmer.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Farmer deleted.", "success")
    return redirect(url_for("farmers.farmer_list"))


@farmers.route("/<int:item_id>/update", methods=["POST"])
@roles_required("administrator")
def farmer_update(item_id):
    item = Farmer.query.get_or_404(item_id)
    name = request.form.get("full_name", "").strip()
    if not name:
        flash("Farmer name is required.", "danger")
        return redirect(url_for("farmers.farmer_list"))
    item.full_name = name
    item.phone = request.form.get("phone", "").strip() or None
    item.address = request.form.get("address", "").strip() or None
    db.session.commit()
    flash("Farmer updated.", "success")
    return redirect(url_for("farmers.farmer_list"))


@farms.route("/")
@login_required
def farm_list():
    farm_items = visible_farms_query().all()

    if current_user.role == "farm_owner":
        farmer_items = Farmer.query.filter_by(
            id=current_user.farmer_id
        ).all()
    else:
        farmer_items = Farmer.query.all()

    return render_template(
        "farms.html",
        farms=farm_items,
        farmers=farmer_items
    )


@farms.route("/add", methods=["POST"])
@roles_required("administrator")
def farm_add():
    try:
        area_hectares = float(request.form.get("area_hectares") or 0)
        farmer_id = int(request.form["farmer_id"])
        if db.session.get(Farmer, farmer_id) is None:
            raise ValueError()
        item = Farm(
            name=request.form["name"].strip(),
            location=request.form.get("location"),
            area_hectares=area_hectares,
            farmer_id=farmer_id
        )

        if not isfinite(item.area_hectares) or item.area_hectares <= 0:
            raise ValueError()

        db.session.add(item)
        db.session.commit()
        flash("Rice field registered.", "success")

    except (ValueError, KeyError):
        db.session.rollback()
        flash(
            "Enter valid farm details and an area greater than zero.",
            "danger"
        )

    return redirect(url_for("farms.farm_list"))


@farms.route("/<int:item_id>/delete", methods=["POST"])
@roles_required("administrator")
def farm_delete(item_id):
    item = Farm.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Farm deleted.", "success")
    return redirect(url_for("farms.farm_list"))


@farms.route("/<int:item_id>/update", methods=["POST"])
@roles_required("administrator")
def farm_update(item_id):
    item = Farm.query.get_or_404(item_id)
    try:
        name = request.form["name"].strip()
        area = float(request.form["area_hectares"])
        farmer_id = int(request.form["farmer_id"])
        if (
            not name
            or not isfinite(area)
            or area <= 0
            or db.session.get(Farmer, farmer_id) is None
        ):
            raise ValueError()
        item.name = name
        item.location = request.form.get("location", "").strip() or None
        item.area_hectares = area
        item.farmer_id = farmer_id
        db.session.commit()
        flash("Rice field updated.", "success")
    except (ValueError, KeyError):
        db.session.rollback()
        flash("Enter valid field details and an area greater than zero.", "danger")
    return redirect(url_for("farms.farm_list"))


@seasons.route("/")
@login_required
def season_list():
    return render_template(
        "seasons.html",
        seasons=Season.query.order_by(Season.year.desc()).all()
    )


@seasons.route("/<int:season_id>")
@login_required
def season_details(season_id):
    season = Season.query.get_or_404(season_id)
    records_query = FarmRecord.query.filter_by(season_id=season.id)
    if current_user.role == "farm_owner":
        records_query = records_query.join(Farm).filter(
            Farm.farmer_id == current_user.farmer_id
        )
    records = records_query.order_by(
        FarmRecord.harvest_date.desc().nullslast(),
        FarmRecord.id.desc()
    ).all()

    participating_farms = []
    distinct_areas = {}
    total_production = 0
    total_cost = 0
    for record in records:
        distinct_areas.setdefault(record.farm_id, record.farm.area_hectares or 0)
        total_production += record.harvested_kg or 0
        total_cost += record.total_cost
    total_area = sum(distinct_areas.values())
    weighted_yield = total_production / total_area if total_area else 0

    for farm_id in distinct_areas:
        farm = db.session.get(Farm, farm_id)
        if farm:
            participating_farms.append(farm)

    return render_template(
        "season_details.html",
        season=season,
        records=records,
        farms=participating_farms,
        total_production=total_production,
        total_cost=total_cost,
        total_area=total_area,
        weighted_yield=weighted_yield
    )


@seasons.route("/add", methods=["POST"])
@roles_required("administrator")
def season_add():
    try:
        name = request.form["name"].strip()
        year = int(request.form["year"])
        if not name or year < 2000 or year > 2100:
            raise ValueError()
        item = Season(
            name=name,
            year=year,
            season_type=request.form["season_type"]
        )
        db.session.add(item)
        db.session.commit()
        flash("Cropping season added.", "success")

    except (ValueError, KeyError):
        db.session.rollback()
        flash("Please enter a valid season and year.", "danger")

    return redirect(url_for("seasons.season_list"))


@seasons.route("/<int:item_id>/delete", methods=["POST"])
@roles_required("administrator")
def season_delete(item_id):
    item = Season.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Season deleted.", "success")
    return redirect(url_for("seasons.season_list"))


@seasons.route("/<int:item_id>/update", methods=["POST"])
@roles_required("administrator")
def season_update(item_id):
    item = Season.query.get_or_404(item_id)
    try:
        name = request.form["name"].strip()
        year = int(request.form["year"])
        season_type = request.form["season_type"].strip()
        if not name or year < 2000 or year > 2100:
            raise ValueError()
        item.name = name
        item.year = year
        item.season_type = season_type or "Wet Season"
        db.session.commit()
        flash("Cropping season updated.", "success")
    except (ValueError, KeyError):
        db.session.rollback()
        flash("Please enter a valid season and year.", "danger")
    return redirect(url_for("seasons.season_list"))


@records.route("/")
@login_required
def record_list():
    search = request.args.get("q", "").strip()
    farm_id = request.args.get("farm_id", "").strip()
    season_id = request.args.get("season_id", "").strip()
    sort = request.args.get("sort", "newest").strip()
    if sort not in {"newest", "oldest", "harvest_desc"}:
        sort = "newest"

    query = visible_records_query()
    if search:
        if current_user.role != "farm_owner":
            query = query.join(Farm)
        query = query.join(Farmer, Farm.farmer_id == Farmer.id).join(Season)
        search_pattern = f"%{search}%"
        query = query.filter(or_(
            Farm.name.ilike(search_pattern),
            Farm.location.ilike(search_pattern),
            Farmer.full_name.ilike(search_pattern),
            FarmRecord.rice_variety.ilike(search_pattern),
            FarmRecord.notes.ilike(search_pattern),
            Season.name.ilike(search_pattern),
            Season.season_type.ilike(search_pattern),
            cast(Season.year, String).ilike(search_pattern),
            cast(FarmRecord.harvest_date, String).ilike(search_pattern),
            cast(FarmRecord.planting_date, String).ilike(search_pattern),
            cast(FarmRecord.harvested_kg, String).ilike(search_pattern),
            FarmRecord.costs.any(or_(
                InputCost.category.ilike(search_pattern),
                InputCost.description.ilike(search_pattern),
                cast(InputCost.amount, String).ilike(search_pattern),
            )),
        ))
    if farm_id:
        try:
            query = query.filter(FarmRecord.farm_id == int(farm_id))
        except ValueError:
            farm_id = ""
    if season_id:
        try:
            query = query.filter(FarmRecord.season_id == int(season_id))
        except ValueError:
            season_id = ""

    if sort == "oldest":
        query = query.order_by(FarmRecord.id.asc())
    elif sort == "harvest_desc":
        query = query.order_by(
            FarmRecord.harvested_kg.desc(),
            FarmRecord.id.desc(),
        )
    else:
        query = query.order_by(FarmRecord.id.desc())

    page = request.args.get("page", 1, type=int)
    pagination = query.paginate(page=page, per_page=10, error_out=False)
    return render_template(
        "records.html",
        records=pagination.items,
        pagination=pagination,
        farms=visible_farms_query().all(),
        seasons=Season.query.order_by(Season.year.desc()).all(),
        search=search,
        selected_farm=farm_id,
        selected_season=season_id,
        sort=sort,
    )


@records.route("/add", methods=["POST"])
@roles_required("administrator", "staff")
def record_add():
    try:
        farm_id = int(request.form["farm_id"])
        farm = Farm.query.get_or_404(farm_id)
        season = db.session.get(Season, int(request.form["season_id"]))
        if season is None:
            raise ValueError()

        item = FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety=request.form["rice_variety"].strip(),
            planting_date=datetime.strptime(
                request.form["planting_date"], "%Y-%m-%d"
            ).date() if request.form.get("planting_date") else None,
            harvest_date=datetime.strptime(
                request.form["harvest_date"], "%Y-%m-%d"
            ).date() if request.form.get("harvest_date") else None,
            harvested_kg=float(
                request.form.get("harvested_kg") or 0
            ),
            notes=request.form.get("notes")
        )

        if (
            not isfinite(item.harvested_kg)
            or item.harvested_kg < 0
            or not item.rice_variety
        ):
            raise ValueError()
        if item.planting_date and item.harvest_date and item.planting_date > item.harvest_date:
            raise ValueError()

        db.session.add(item)
        db.session.commit()
        db.session.add(Notification(
            target_role="administrator",
            title="Harvest record saved",
            message=f"{current_user.effective_name} saved a harvest record for {item.farm.name}.",
            category="harvest"
        ))
        db.session.commit()
        flash("Harvest record saved.", "success")

    except (ValueError, KeyError):
        db.session.rollback()
        flash(
            "Check the record details. Harvest must be zero or more.",
            "danger"
        )

    return redirect(url_for("records.record_list"))


@records.route("/<int:item_id>/cost", methods=["POST"])
@roles_required("administrator", "staff")
def cost_add(item_id):
    try:
        FarmRecord.query.get_or_404(item_id)
        amount = float(request.form["amount"])

        if not isfinite(amount) or amount < 0:
            raise ValueError()

        db.session.add(InputCost(
            record_id=item_id,
            category=request.form["category"],
            description=request.form.get("description"),
            amount=amount
        ))
        db.session.commit()
        db.session.add(Notification(
            target_role="administrator",
            title="Input cost added",
            message=f"{current_user.effective_name} added a ₱{amount:,.2f} input cost.",
            category="cost"
        ))
        db.session.commit()
        flash("Input cost added.", "success")

    except (ValueError, KeyError):
        db.session.rollback()
        flash("Enter a valid cost amount.", "danger")

    return redirect(url_for("records.record_list"))


@records.route("/<int:item_id>/delete", methods=["POST"])
@roles_required("administrator")
def record_delete(item_id):
    item = FarmRecord.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Record deleted.", "success")
    return redirect(url_for("records.record_list"))


@records.route("/<int:item_id>/update", methods=["POST"])
@roles_required("administrator", "staff")
def record_update(item_id):
    item = visible_records_query().filter(FarmRecord.id == item_id).first()
    if item is None:
        abort(404)
    try:
        farm = db.session.get(Farm, int(request.form["farm_id"]))
        season = db.session.get(Season, int(request.form["season_id"]))
        if farm is None or season is None:
            raise ValueError()
        item.farm_id = farm.id
        item.season_id = season.id
        item.rice_variety = request.form["rice_variety"].strip()
        item.planting_date = datetime.strptime(
            request.form["planting_date"], "%Y-%m-%d"
        ).date() if request.form.get("planting_date") else None
        item.harvest_date = datetime.strptime(
            request.form["harvest_date"], "%Y-%m-%d"
        ).date() if request.form.get("harvest_date") else None
        item.harvested_kg = float(request.form.get("harvested_kg") or 0)
        item.notes = request.form.get("notes", "").strip() or None
        if (
            not isfinite(item.harvested_kg)
            or item.harvested_kg < 0
            or not item.rice_variety
        ):
            raise ValueError()
        if item.planting_date and item.harvest_date and item.planting_date > item.harvest_date:
            raise ValueError()
        db.session.commit()
        flash("Harvest record updated.", "success")
    except (ValueError, KeyError):
        db.session.rollback()
        flash("Check the record details and dates.", "danger")
    return redirect(url_for("records.record_list"))


@records.route("/cost/<int:item_id>/update", methods=["POST"])
@roles_required("administrator", "staff")
def cost_update(item_id):
    item = InputCost.query.get_or_404(item_id)
    if current_user.role == "staff":
        record = visible_records_query().filter(FarmRecord.id == item.record_id).first()
        if record is None:
            abort(403)
    try:
        amount = float(request.form["amount"])
        if not isfinite(amount) or amount < 0:
            raise ValueError()
        item.category = request.form["category"].strip()
        item.description = request.form.get("description", "").strip() or None
        item.amount = amount
        db.session.commit()
        flash("Input cost updated.", "success")
    except (ValueError, KeyError):
        db.session.rollback()
        flash("Enter a valid cost amount.", "danger")
    return redirect(url_for("records.record_list"))


@records.route("/cost/<int:item_id>/delete", methods=["POST"])
@roles_required("administrator")
def cost_delete(item_id):
    item = InputCost.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Input cost deleted.", "success")
    return redirect(url_for("records.record_list"))


@analytics.route("/")
@login_required
def analytics_page():
    farm_id = request.args.get("farm_id", "").strip()
    season_id = request.args.get("season_id", "").strip()
    crop_year = request.args.get("crop_year", "").strip()
    start_date_text = request.args.get("start_date", "").strip()
    end_date_text = request.args.get("end_date", "").strip()

    def parse_id_filter(value, label, minimum=None, maximum=None):
        if not value:
            return None, ""
        try:
            parsed = int(value)
        except ValueError:
            flash(f"Invalid {label} filter.", "danger")
            return None, ""
        if (
            parsed <= 0
            or (minimum is not None and parsed < minimum)
            or (maximum is not None and parsed > maximum)
        ):
            flash(f"Invalid {label} filter.", "danger")
            return None, ""
        return parsed, str(parsed)

    farm_id_filter, selected_farm = parse_id_filter(farm_id, "farm")
    season_id_filter, selected_season = parse_id_filter(season_id, "season")
    crop_year_filter, crop_year = parse_id_filter(
        crop_year,
        "crop year",
        minimum=2000,
        maximum=2100,
    )

    def parse_date(value):
        if not value:
            return None
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return None

    start_date = parse_date(start_date_text)
    end_date = parse_date(end_date_text)
    if start_date_text and start_date is None:
        flash("Invalid start date.", "danger")
        start_date_text = ""
    if end_date_text and end_date is None:
        flash("Invalid end date.", "danger")
        end_date_text = ""
    if start_date and end_date and start_date > end_date:
        flash("Start date cannot be after end date.", "danger")
        start_date = end_date = None
        start_date_text = end_date_text = ""

    analytics = build_analytics(
        current_user,
        farm_id=farm_id_filter,
        season_id=season_id_filter,
        crop_year=crop_year_filter,
        start_date=start_date,
        end_date=end_date
    )
    trend_chart = make_trend_chart(analytics["trend_by_variety"])
    farm_chart = make_farm_chart(analytics["farm_variety_summary"])
    variety_chart = make_variety_chart(analytics["variety_summary"])
    return render_template(
        "analytics.html",
        analytics=analytics,
        trend_chart=trend_chart,
        farm_chart=farm_chart,
        variety_chart=variety_chart,
        farms=visible_farms_query().order_by(Farm.name).all(),
        seasons=Season.query.order_by(Season.year.desc(), Season.name).all(),
        crop_year=crop_year,
        selected_farm=selected_farm,
        selected_season=selected_season,
        start_date=start_date_text,
        end_date=end_date_text
    )


def _normalise_import_name(value):
    return " ".join(str(value or "").strip().split()).casefold()


def _parse_import_number(value, label, default=None):
    if value is None or str(value).strip() == "":
        if default is not None:
            return default
        raise ValueError(f"{label} is required.")
    text = str(value).strip().replace(",", "").replace("₱", "").replace("PHP", "")
    try:
        number = float(text)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a valid number.")
    if not isfinite(number):
        raise ValueError(f"{label} must be a finite number.")
    return number


def _parse_import_date(value, label):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for date_format in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    raise ValueError(f"{label} must use YYYY-MM-DD, MM/DD/YYYY, or DD/MM/YYYY.")


def _read_import_rows(uploaded_file):
    filename = (uploaded_file.filename or "").lower()
    raw = uploaded_file.read()
    if filename.endswith(".xlsx"):
        workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        sheet = workbook.active
        values = sheet.iter_rows(values_only=True)
        try:
            headers = next(values)
        except StopIteration:
            raise ValueError("The Excel file has no header row.")
        headers = [str(value).strip().lstrip("\ufeff") if value is not None else "" for value in headers]
        rows = []
        for values_row in values:
            if not values_row or all(value is None or str(value).strip() == "" for value in values_row):
                continue
            rows.append({headers[index]: values_row[index] if index < len(values_row) else None for index in range(len(headers)) if headers[index]})
        workbook.close()
        return headers, rows

    if not filename.endswith(".csv"):
        raise ValueError("Please upload a .csv or .xlsx file.")
    try:
        text_data = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("CSV must be encoded as UTF-8 (with or without BOM).")
    sample = text_data[:8192]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;").delimiter
    except csv.Error:
        first_line = sample.splitlines()[0] if sample.splitlines() else ""
        delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.reader(io.StringIO(text_data), delimiter=delimiter)
    try:
        raw_headers = next(reader)
    except StopIteration:
        raise ValueError("The CSV file has no header row.")
    headers = [str(header or "").strip().lstrip("\ufeff") for header in raw_headers]
    if not headers:
        raise ValueError("The CSV file has no header row.")
    rows = []
    numeric_columns = [headers.index(name) for name in ("Area (ha)", "Year", "Harvest (kg)", "Yield (kg/ha)", "Input cost (PHP)") if name in headers]
    for source_row_number, source_row in enumerate(reader, start=2):
        if not source_row or all(str(value or "").strip() == "" for value in source_row):
            continue
        # Recover common unquoted thousands separators (for example 12,500)
        # when they cause an otherwise valid comma-delimited row to have extra cells.
        while len(source_row) > len(headers):
            merged = False
            for column_index in numeric_columns:
                if column_index + 1 >= len(source_row):
                    continue
                left = str(source_row[column_index]).strip()
                right = str(source_row[column_index + 1]).strip()
                if re.fullmatch(r"\d+", left) and re.fullmatch(r"\d{3}(?:\.\d+)?", right):
                    source_row[column_index] = left + right
                    del source_row[column_index + 1]
                    merged = True
                    break
            if not merged:
                break
        if len(source_row) > len(headers):
            raise ValueError(
                f"Row {source_row_number}: extra columns detected. "
                "Quote text values that contain the delimiter."
            )
        source_row += [""] * (len(headers) - len(source_row))
        row = {headers[index]: source_row[index] for index in range(len(headers)) if headers[index]}
        rows.append(row)
    return headers, rows


def _report_rows(records):
    rows = []
    for record in records:
        rows.append({
            "Farmer": record.farm.farmer.full_name,
            "Farm": record.farm.name,
            "Location": record.farm.location or "",
            "Area (ha)": record.farm.area_hectares or 0,
            "Season": record.season.name,
            "Year": record.season.year,
            "Rice variety": record.rice_variety,
            "Planting date": record.planting_date.isoformat() if record.planting_date else "",
            "Harvest date": record.harvest_date.isoformat() if record.harvest_date else "",
            "Harvest (kg)": record.harvested_kg,
            "Yield (kg/ha)": round(record.yield_per_hectare, 2),
            "Input cost (PHP)": round(record.total_cost, 2),
        })
    return rows


def _export_records(format_name):
    rows = _report_rows(visible_records_query().order_by(FarmRecord.id.asc()).all())
    fields = [
        "Farmer", "Farm", "Location", "Area (ha)", "Season", "Year",
        "Rice variety", "Planting date", "Harvest date", "Harvest (kg)",
        "Yield (kg/ha)", "Input cost (PHP)",
    ]
    if format_name == "csv":
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        return Response(output.getvalue(), mimetype="text/csv; charset=utf-8", headers={
            "Content-Disposition": "attachment; filename=rice_farm_report.csv"
        })
    if format_name == "json":
        return Response(json.dumps(rows, ensure_ascii=False, indent=2), mimetype="application/json", headers={
            "Content-Disposition": "attachment; filename=rice_farm_report.json"
        })
    if format_name == "xlsx":
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Rice Production"
        sheet.append(fields)
        for row in rows:
            sheet.append([row[field] for field in fields])
        header_fill = PatternFill("solid", fgColor="254D35")
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column_cells in sheet.columns:
            column_letter = column_cells[0].column_letter
            width = max((len(str(cell.value or "")) for cell in column_cells), default=10)
            sheet.column_dimensions[column_letter].width = min(max(width + 2, 12), 34)
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                if cell.column in (4, 10, 11, 12) and isinstance(cell.value, (int, float)):
                    cell.number_format = '#,##0.00'
        output = io.BytesIO()
        workbook.save(output)
        output.seek(0)
        return Response(output.getvalue(), mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={
            "Content-Disposition": "attachment; filename=rice_farm_report.xlsx"
        })
    if format_name == "print":
        return render_template("print_report.html", rows=rows, generated_at=datetime.now())
    if format_name == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

        output = io.BytesIO()
        page_size = landscape(A4)
        document = SimpleDocTemplate(
            output, pagesize=page_size, rightMargin=9 * mm, leftMargin=9 * mm,
            topMargin=10 * mm, bottomMargin=10 * mm,
            title="PalayTrack Rice Production Report",
        )
        styles = getSampleStyleSheet()
        elements = [
            Paragraph("PALAYTRACK — Rice Production Report", styles["Title"]),
            Paragraph(f"Generated {datetime.now().strftime('%B %d, %Y %I:%M %p')}", styles["Normal"]),
            Spacer(1, 5 * mm),
        ]
        pdf_fields = [
            "Farmer", "Farm", "Location", "Season", "Year", "Rice variety",
            "Planting date", "Harvest date", "Harvest (kg)", "Yield (kg/ha)", "Input cost (PHP)",
        ]
        table_data = [pdf_fields]
        for row in rows:
            table_data.append([
                str(row.get(field, "") if row.get(field, "") is not None else "")
                for field in pdf_fields
            ])
        widths = [70, 70, 58, 58, 30, 62, 58, 58, 52, 55, 62]
        report_table = Table(table_data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        report_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254d35")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 6.5),
            ("LEADING", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dce4d8")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7f1")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(report_table)
        document.build(elements)
        output.seek(0)
        return Response(output.getvalue(), mimetype="application/pdf", headers={
            "Content-Disposition": "attachment; filename=rice_farm_report.pdf"
        })
    raise ValueError("Unsupported export format.")


@reports.route("/import", methods=["POST"])
@roles_required("administrator", "staff")
def csv_import():
    uploaded_file = request.files.get("file")
    if not uploaded_file or not uploaded_file.filename:
        flash("Please select a CSV or Excel file.", "danger")
        return redirect(url_for("records.record_list"))

    try:
        headers, rows = _read_import_rows(uploaded_file)
        header_set = set(headers)
        required_headers = {"Farmer", "Farm", "Season", "Year", "Rice variety", "Harvest (kg)"}
        missing_headers = sorted(required_headers - header_set)
        if missing_headers:
            raise ValueError("Missing required column(s): " + ", ".join(missing_headers))
        if not rows:
            raise ValueError("The uploaded file has no data rows.")

        staged_farmers = {}
        staged_farms = {}
        staged_seasons = {}
        prepared = []
        errors = []
        seen = set()

        for row_number, row in enumerate(rows, start=2):
            try:
                farmer_name = " ".join(str(row.get("Farmer") or "").strip().split())
                farm_name = " ".join(str(row.get("Farm") or "").strip().split())
                season_name = " ".join(str(row.get("Season") or "").strip().split())
                variety = " ".join(str(row.get("Rice variety") or "").strip().split())
                if not all([farmer_name, farm_name, season_name, variety]):
                    raise ValueError("Farmer, Farm, Season, and Rice variety are required.")
                if len(farmer_name) > 150 or len(farm_name) > 120 or len(season_name) > 100 or len(variety) > 100:
                    raise ValueError("Farmer, Farm, Season, or Rice variety exceeds the allowed field length.")

                year_value = _parse_import_number(row.get("Year"), "Year")
                if not year_value.is_integer() or not 2000 <= int(year_value) <= 2100:
                    raise ValueError("Year must be a whole year between 2000 and 2100.")
                year = int(year_value)
                harvest_kg = _parse_import_number(row.get("Harvest (kg)"), "Harvest (kg)")
                total_cost = _parse_import_number(row.get("Input cost (PHP)"), "Input cost (PHP)", default=0)
                if harvest_kg < 0 or total_cost < 0:
                    raise ValueError("Harvest and input cost cannot be negative.")
                area_value = _parse_import_number(row.get("Area (ha)"), "Area (ha)", default=None) if row.get("Area (ha)") not in (None, "") else None
                if area_value is not None and area_value < 0:
                    raise ValueError("Area (ha) cannot be negative.")
                planting_date = _parse_import_date(row.get("Planting date"), "Planting date")
                harvest_date = _parse_import_date(row.get("Harvest date"), "Harvest date")
                if planting_date and harvest_date and planting_date > harvest_date:
                    raise ValueError("Planting date cannot be later than harvest date.")

                farmer_key = _normalise_import_name(farmer_name)
                farmer = staged_farmers.get(farmer_key)
                if farmer is None:
                    farmer_matches = Farmer.query.filter(func.lower(func.trim(Farmer.full_name)) == farmer_key).all()
                    if len(farmer_matches) > 1:
                        raise ValueError("Farmer name matches multiple existing farmers; please use a unique farmer name.")
                    farmer = farmer_matches[0] if farmer_matches else Farmer(full_name=farmer_name)
                    if not farmer_matches:
                        staged_farmers[farmer_key] = farmer

                farm_key = (farmer_key, _normalise_import_name(farm_name))
                farm = staged_farms.get(farm_key)
                if farm is None:
                    farm_matches = []
                    if farmer.id is not None:
                        farm_matches = Farm.query.filter(
                            Farm.farmer_id == farmer.id,
                            func.lower(func.trim(Farm.name)) == _normalise_import_name(farm_name)
                        ).all()
                    if len(farm_matches) > 1:
                        raise ValueError("Farm name matches multiple farms for this farmer; please make the farm name unique.")
                    if farm_matches:
                        farm = farm_matches[0]
                    else:
                        if area_value is None or area_value <= 0:
                            raise ValueError("Area (ha) greater than zero is required when creating a new farm.")
                        farm_values = {
                            "name": farm_name,
                            "location": str(row.get("Location") or "").strip() or None,
                            "area_hectares": area_value,
                        }
                        # Keep new objects transient during validation. Setting a
                        # relationship on a persistent Farmer can cascade-add a
                        # Farm and trigger an autoflush before every row is checked.
                        if farmer.id is not None:
                            farm = Farm(farmer_id=farmer.id, **farm_values)
                        else:
                            farm = Farm(farmer=farmer, **farm_values)
                        staged_farms[farm_key] = farm

                season_key = (_normalise_import_name(season_name), year)
                season = staged_seasons.get(season_key)
                if season is None:
                    season_matches = Season.query.filter(
                        func.lower(func.trim(Season.name)) == season_key[0],
                        Season.year == year
                    ).all()
                    if len(season_matches) > 1:
                        raise ValueError("Season name and year match multiple existing seasons.")
                    if season_matches:
                        season = season_matches[0]
                    else:
                        inferred_type = "Dry Season" if "dry" in season_name.casefold() else "Wet Season"
                        season = Season(name=season_name, year=year, season_type=inferred_type)
                        staged_seasons[season_key] = season

                duplicate_key = (
                    farmer_key, _normalise_import_name(farm_name), season_key,
                    variety.casefold(), planting_date, harvest_date, round(harvest_kg, 6)
                )
                if duplicate_key in seen:
                    raise ValueError("Duplicate harvest row in this uploaded file.")
                if farm.id is not None and season.id is not None:
                    existing = FarmRecord.query.filter(
                        FarmRecord.farm_id == farm.id,
                        FarmRecord.season_id == season.id,
                        func.lower(func.trim(FarmRecord.rice_variety)) == variety.casefold(),
                        FarmRecord.planting_date == planting_date,
                        FarmRecord.harvest_date == harvest_date,
                        FarmRecord.harvested_kg == harvest_kg,
                    ).first()
                    if existing:
                        raise ValueError("This harvest record already exists in PalayTrack.")
                seen.add(duplicate_key)
                prepared.append((farm, season, variety, planting_date, harvest_date, harvest_kg, total_cost))

            except (ValueError, KeyError, TypeError) as exc:
                errors.append(f"Row {row_number}: {exc}")

        if errors:
            preview = " | ".join(errors[:20])
            extra = f" | and {len(errors) - 20} more error(s)" if len(errors) > 20 else ""
            flash(f"Import cancelled. No records were added. {preview}{extra}", "danger")
            db.session.rollback()
            return redirect(url_for("records.record_list"))

        # Create missing related entities only after every row has passed validation.
        for farmer in staged_farmers.values():
            db.session.add(farmer)
        db.session.flush()
        for farm in staged_farms.values():
            db.session.add(farm)
        for season in staged_seasons.values():
            db.session.add(season)
        db.session.flush()

        for farm, season, variety, planting_date, harvest_date, harvest_kg, total_cost in prepared:
            item = FarmRecord(
                farm_id=farm.id, season_id=season.id, rice_variety=variety,
                planting_date=planting_date, harvest_date=harvest_date,
                harvested_kg=harvest_kg,
            )
            db.session.add(item)
            db.session.flush()
            if total_cost > 0:
                db.session.add(InputCost(
                    record_id=item.id, category="Imported total",
                    description="Total imported from CSV/Excel report", amount=total_cost,
                ))
        db.session.commit()
        flash(
            f"Successfully imported {len(prepared)} harvest record(s). "
            f"Created {len(staged_farmers)} farmer(s), {len(staged_farms)} farm(s), "
            f"and {len(staged_seasons)} season(s) where missing.",
            "success",
        )
    except Exception as exc:
        db.session.rollback()
        if isinstance(exc, ValueError):
            flash(f"Import failed: {exc}", "danger")
        else:
            current_app.logger.exception("PalayTrack import failed")
            flash("Import failed. No records were saved. Check the file format and try again.", "danger")
    return redirect(url_for("records.record_list"))


@reports.route("/csv")
@roles_required("administrator", "staff")
def csv_report():
    # Backward-compatible endpoint retained for existing bookmarks and links.
    return _export_records("csv")


@reports.route("/export")
@roles_required("administrator", "staff")
def export_report():
    requested_format = (request.args.get("format") or "csv").strip().lower()
    aliases = {"excel": "xlsx", "xls": "xlsx", "printable": "print", "html": "print"}
    requested_format = aliases.get(requested_format, requested_format)
    if requested_format not in {"csv", "xlsx", "json", "pdf", "print"}:
        flash("Choose CSV, Excel, JSON, or Printable/PDF Report.", "danger")
        return redirect(url_for("records.record_list"))
    return _export_records(requested_format)


@notifications.route("/")
@login_required
def notification_list():
    preference = UserPreference.query.filter_by(user_id=current_user.id).first()
    if preference is not None and not preference.notifications_enabled:
        return render_template(
            "notifications.html",
            notifications=[],
            notifications_disabled=True
        )

    query = visible_notifications_query()

    items = query.order_by(Notification.created_at.desc()).all()
    return render_template(
        "notifications.html",
        notifications=items,
        notifications_disabled=False
    )


@notifications.route("/<int:item_id>/read", methods=["POST"])
@login_required
def notification_mark_read(item_id):
    item = Notification.query.get_or_404(item_id)
    visible = visible_notifications_query().filter(
        Notification.id == item_id
    ).first()
    if visible is None:
        abort(403)

    item.is_read = True
    db.session.commit()
    flash("Notification marked as read.", "success")
    return redirect(url_for("notifications.notification_list"))


@notifications.route("/read-all", methods=["POST"])
@login_required
def notification_mark_all_read():
    items = visible_notifications_query().filter(
        Notification.is_read.is_(False)
    ).all()

    for item in items:
        item.is_read = True
    db.session.commit()
    flash(f"{len(items)} notification(s) marked as read.", "success")
    return redirect(url_for("notifications.notification_list"))


# Personal preferences: each logged-in account has its own settings.
@settings.route("/personal", methods=["GET", "POST"])
@login_required
def personal_settings():
    preference = UserPreference.query.filter_by(user_id=current_user.id).first()

    if preference is None:
        preference = UserPreference(user_id=current_user.id)
        db.session.add(preference)
        db.session.commit()

    if request.method == "POST":
        theme = request.form.get("theme", "light")
        if theme not in ("light", "dark"):
            flash("Invalid theme selection.", "danger")
            return redirect(url_for("settings.personal_settings"))

        display_name = request.form.get("display_name", "").strip()
        if len(display_name) > 120:
            flash("Display name must be 120 characters or fewer.", "danger")
            return redirect(url_for("settings.personal_settings"))

        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")
        if new_password or confirm_password:
            if not current_password or not current_user.check_password(current_password):
                flash("The current password is incorrect.", "danger")
                return redirect(url_for("settings.personal_settings"))
            if len(new_password) < 8:
                flash("New password must be at least 8 characters.", "danger")
                return redirect(url_for("settings.personal_settings"))
            if new_password != confirm_password:
                flash("New password and confirmation do not match.", "danger")
                return redirect(url_for("settings.personal_settings"))
            current_user.set_password(new_password)

        current_user.display_name = display_name or None
        preference.theme = theme
        preference.compact_sidebar = request.form.get("compact_sidebar") == "on"
        preference.notifications_enabled = request.form.get("notifications_enabled") == "on"

        db.session.commit()
        flash("Your personal settings have been saved.", "success")
        return redirect(url_for("settings.personal_settings"))

    return render_template(
        "personal_settings.html",
        preference=preference
    )


# Administrator-only user and account management.
@settings.route("/users")
@roles_required("administrator")
def user_management():
    search = request.args.get("q", "").strip()
    query = User.query

    if search:
        query = query.filter(or_(
            User.username.ilike(f"%{search}%"),
            User.display_name.ilike(f"%{search}%")
        ))

    users = query.order_by(User.role, User.username).all()
    return render_template(
        "user_management.html",
        users=users,
        search=search,
        farmers=Farmer.query.order_by(Farmer.full_name).all()
    )


@settings.route("/users/add", methods=["POST"])
@roles_required("administrator")
def user_management_add():
    username = request.form.get("username", "").strip()
    display_name = request.form.get("display_name", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "").strip()
    farmer_id = request.form.get("farmer_id", "").strip()

    if not username or len(username) > 80:
        flash("A valid username is required.", "danger")
        return redirect(url_for("settings.user_management"))
    if len(password) < 8:
        flash("Password must be at least 8 characters.", "danger")
        return redirect(url_for("settings.user_management"))
    if role not in {"administrator", "staff", "farm_owner"}:
        flash("Invalid account role selected.", "danger")
        return redirect(url_for("settings.user_management"))
    if User.query.filter(db.func.lower(User.username) == username.lower()).first():
        flash("That username is already in use.", "danger")
        return redirect(url_for("settings.user_management"))

    linked_farmer_id = None
    if role == "farm_owner":
        if not farmer_id:
            flash("Select a farmer profile for a Farm Owner account.", "danger")
            return redirect(url_for("settings.user_management"))
        try:
            linked_farmer_id = int(farmer_id)
        except ValueError:
            flash("Select a valid farmer profile for this account.", "danger")
            return redirect(url_for("settings.user_management"))
        if db.session.get(Farmer, linked_farmer_id) is None:
            flash("The selected farmer profile does not exist.", "danger")
            return redirect(url_for("settings.user_management"))

    user = User(
        username=username,
        display_name=display_name or None,
        role=role,
        is_active=True,
        farmer_id=linked_farmer_id
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    flash("User account created successfully.", "success")
    return redirect(url_for("settings.user_management"))


@settings.route("/users/<int:user_id>/update", methods=["POST"])
@roles_required("administrator")
def user_management_update(user_id):
    user = User.query.get_or_404(user_id)
    display_name = request.form.get("display_name", "").strip()
    password = request.form.get("password", "")
    farmer_id = request.form.get("farmer_id", "").strip()

    if len(display_name) > 120:
        flash("Display name must be 120 characters or fewer.", "danger")
        return redirect(url_for("settings.user_management"))

    allowed_roles = {"administrator", "staff", "farm_owner"}
    new_role = request.form.get("role", "").strip()
    new_status = request.form.get("is_active") == "on"

    if new_role not in allowed_roles:
        flash("Invalid account role selected.", "danger")
        return redirect(url_for("settings.user_management"))

    if user.id == current_user.id and (
        new_role != "administrator" or not new_status
    ):
        flash("You cannot deactivate or change the role of your own account.", "danger")
        return redirect(url_for("settings.user_management"))

    if user.role == "administrator" and user.is_active:
        remaining_admins = User.query.filter(
            User.role == "administrator",
            User.is_active.is_(True),
            User.id != user.id
        ).count()

        if (new_role != "administrator" or not new_status) and remaining_admins == 0:
            flash("The last active Administrator account must be protected.", "danger")
            return redirect(url_for("settings.user_management"))

    linked_farmer_id = None
    if new_role == "farm_owner":
        if not farmer_id:
            flash("Select a farmer profile for a Farm Owner account.", "danger")
            return redirect(url_for("settings.user_management"))
        try:
            linked_farmer_id = int(farmer_id)
        except ValueError:
            flash("Select a valid farmer profile for this account.", "danger")
            return redirect(url_for("settings.user_management"))
        if db.session.get(Farmer, linked_farmer_id) is None:
            flash("The selected farmer profile does not exist.", "danger")
            return redirect(url_for("settings.user_management"))

    user.role = new_role
    user.is_active = new_status
    user.display_name = display_name or None
    user.farmer_id = linked_farmer_id
    if password:
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return redirect(url_for("settings.user_management"))
        user.set_password(password)
    db.session.commit()

    flash("User account updated successfully.", "success")
    return redirect(url_for("settings.user_management"))


# System-wide settings: administrator access only.
@settings.route("/system", methods=["GET", "POST"])
@roles_required("administrator")
def system_settings():
    defaults = {
        "app_name": "PalayTrack",
        "organization_name": "",
        "office_address": "",
        "contact_email": "",
        "contact_phone": "",
        "date_format": "YYYY-MM-DD",
        "timezone": "Asia/Manila",
        "default_crop_year": str(__import__("datetime").date.today().year),
        "announcement": ""
    }

    saved = {
        item.key: item.value
        for item in SystemSetting.query.filter(
            SystemSetting.key.in_(list(defaults.keys()))
        ).all()
    }
    values = {**defaults, **saved}

    if request.method == "POST":
        submitted = {
            "app_name": request.form.get("app_name", "").strip(),
            "organization_name": request.form.get("organization_name", "").strip(),
            "office_address": request.form.get("office_address", "").strip(),
            "contact_email": request.form.get("contact_email", "").strip(),
            "contact_phone": request.form.get("contact_phone", "").strip(),
            "date_format": request.form.get("date_format", "YYYY-MM-DD").strip(),
            "timezone": request.form.get("timezone", "Asia/Manila").strip(),
            "default_crop_year": request.form.get("default_crop_year", "").strip(),
            "announcement": request.form.get("announcement", "").strip()
        }

        if not submitted["app_name"]:
            flash("Application name cannot be empty.", "danger")
            return redirect(url_for("settings.system_settings"))

        if submitted["date_format"] not in ["YYYY-MM-DD", "MM/DD/YYYY", "DD/MM/YYYY"]:
            flash("Invalid date format selected.", "danger")
            return redirect(url_for("settings.system_settings"))

        if submitted["timezone"] not in ["Asia/Manila", "UTC", "Asia/Singapore"]:
            flash("Invalid time zone selected.", "danger")
            return redirect(url_for("settings.system_settings"))

        if not submitted["default_crop_year"].isdigit() or len(submitted["default_crop_year"]) != 4:
            flash("Default crop year must be a four-digit year.", "danger")
            return redirect(url_for("settings.system_settings"))

        for key, value in submitted.items():
            item = SystemSetting.query.filter_by(key=key).first()
            if item is None:
                item = SystemSetting(key=key, value=value)
                db.session.add(item)
            else:
                item.value = value

        db.session.commit()
        flash("General and system settings have been saved.", "success")
        return redirect(url_for("settings.system_settings"))

    return render_template(
        "system_settings.html",
        system_settings=values
    )
