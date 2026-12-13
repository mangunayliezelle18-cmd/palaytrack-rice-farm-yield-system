from datetime import datetime
from math import isfinite

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import func

from .extensions import db
from .models import Farm, FarmRecord, Season


api = Blueprint("api", __name__, url_prefix="/api")


def api_error(message, status):
    return jsonify({
        "success": False,
        "error": {
            "message": message,
            "status": status,
        },
    }), status


def accessible_records():
    query = FarmRecord.query.join(Farm)
    if current_user.role == "farm_owner":
        query = query.filter(Farm.farmer_id == current_user.farmer_id)
    return query


def serialize_record(record):
    return {
        "id": record.id,
        "farm_id": record.farm_id,
        "farm_name": record.farm.name,
        "farmer_id": record.farm.farmer_id,
        "season_id": record.season_id,
        "season_name": record.season.name,
        "season_year": record.season.year,
        "rice_variety": record.rice_variety,
        "planting_date": (
            record.planting_date.isoformat()
            if record.planting_date else None
        ),
        "harvest_date": (
            record.harvest_date.isoformat()
            if record.harvest_date else None
        ),
        "harvested_kg": record.harvested_kg,
        "area_hectares": record.area,
        "yield_per_hectare": round(record.yield_per_hectare, 2),
        "total_cost": round(record.total_cost, 2),
        "cost_per_hectare": round(record.cost_per_hectare, 2),
        "notes": record.notes,
    }


def parse_record_payload(data):
    if not isinstance(data, dict):
        raise ValueError("A JSON object is required.")

    try:
        farm_id = int(data["farm_id"])
        season_id = int(data["season_id"])
        variety = str(data["rice_variety"]).strip()
        harvested_kg = float(data["harvested_kg"])
    except (KeyError, TypeError, ValueError):
        raise ValueError(
            "farm_id, season_id, rice_variety, and harvested_kg are required."
        )

    if farm_id <= 0 or season_id <= 0:
        raise ValueError("Farm and season IDs must be positive integers.")

    if not variety or len(variety) > 100:
        raise ValueError("Rice variety is required and must not exceed 100 characters.")

    if not isfinite(harvested_kg) or harvested_kg < 0:
        raise ValueError("Harvested kilograms must be a non-negative number.")

    def parse_date(field):
        value = data.get(field)
        if value in (None, ""):
            return None
        if not isinstance(value, str):
            raise ValueError(f"{field} must use YYYY-MM-DD format.")
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError(f"{field} must use YYYY-MM-DD format.")

    planting_date = parse_date("planting_date")
    harvest_date = parse_date("harvest_date")

    if planting_date and harvest_date and planting_date > harvest_date:
        raise ValueError("Planting date cannot be later than harvest date.")

    notes = data.get("notes")
    if notes is not None and not isinstance(notes, str):
        raise ValueError("Notes must be text.")

    return {
        "farm_id": farm_id,
        "season_id": season_id,
        "rice_variety": variety,
        "harvested_kg": harvested_kg,
        "planting_date": planting_date,
        "harvest_date": harvest_date,
        "notes": notes.strip() or None if notes else None,
    }


def validate_related_objects(payload):
    farm = db.session.get(Farm, payload["farm_id"])
    season = db.session.get(Season, payload["season_id"])

    if farm is None:
        return None, None, ("Farm not found.", 404)

    if season is None:
        return None, None, ("Season not found.", 404)

    if current_user.role == "farm_owner":
        if farm.farmer_id != current_user.farmer_id:
            return None, None, ("You cannot access this farm.", 403)

    return farm, season, None


@api.route("/records", methods=["GET"])
@login_required
def list_records():
    records = accessible_records().order_by(FarmRecord.id.desc()).all()
    return jsonify({
        "success": True,
        "count": len(records),
        "data": [serialize_record(record) for record in records],
    }), 200


@api.route("/records/<int:record_id>", methods=["GET"])
@login_required
def get_record(record_id):
    record = accessible_records().filter(
        FarmRecord.id == record_id
    ).first()

    if record is None:
        return api_error("Harvest record not found.", 404)

    return jsonify({
        "success": True,
        "data": serialize_record(record),
    }), 200


@api.route("/records", methods=["POST"])
@login_required
def create_record():
    if current_user.role not in {"administrator", "staff"}:
        return api_error("You are not allowed to create records.", 403)
    if not request.is_json:
        return api_error("Content-Type must be application/json.", 415)

    try:
        payload = parse_record_payload(request.get_json(silent=True))
    except ValueError as exc:
        return api_error(str(exc), 400)

    farm, season, error = validate_related_objects(payload)
    if error:
        return api_error(error[0], error[1])

    record = FarmRecord(**payload)

    try:
        db.session.add(record)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return api_error("Unable to save harvest record.", 500)

    return jsonify({
        "success": True,
        "message": "Harvest record created.",
        "data": serialize_record(record),
    }), 201


@api.route("/records/<int:record_id>", methods=["PUT"])
@login_required
def update_record(record_id):
    if current_user.role not in {"administrator", "staff"}:
        return api_error("You are not allowed to update records.", 403)

    if not request.is_json:
        return api_error("Content-Type must be application/json.", 415)

    record = accessible_records().filter(
        FarmRecord.id == record_id
    ).first()

    if record is None:
        return api_error("Harvest record not found.", 404)

    try:
        payload = parse_record_payload(request.get_json(silent=True))
    except ValueError as exc:
        return api_error(str(exc), 400)

    farm, season, error = validate_related_objects(payload)
    if error:
        return api_error(error[0], error[1])

    try:
        for field, value in payload.items():
            setattr(record, field, value)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return api_error("Unable to update harvest record.", 500)

    return jsonify({
        "success": True,
        "message": "Harvest record updated.",
        "data": serialize_record(record),
    }), 200
