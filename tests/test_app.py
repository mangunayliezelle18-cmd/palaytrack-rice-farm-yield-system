def test_login_page_loads(client):
    assert client.get("/login").status_code == 200

def test_dashboard_requires_login(client):
    response=client.get("/")
    assert response.status_code in (302,401)


def test_architecture_route_requires_login(client):
    response = client.get("/architecture")
    assert response.status_code in (302, 401)


def test_architecture_page_loads_for_authenticated_roles(app, client):
    from app.extensions import db
    from app.models import Farmer, User

    with app.app_context():
        farmer = Farmer(full_name="Architecture Owner")
        db.session.add(farmer)
        db.session.flush()
        accounts = [
            User(username="architecture-admin", role="administrator"),
            User(username="architecture-staff", role="staff"),
            User(username="architecture-owner", role="farm_owner", farmer_id=farmer.id),
        ]
        for account in accounts:
            account.set_password("password123")
        db.session.add_all(accounts)
        db.session.commit()

    for username in ("architecture-admin", "architecture-staff", "architecture-owner"):
        client.get("/login")
        with client.session_transaction() as session:
            csrf_token = session["_csrf_token"]
        response = client.post(
            "/login",
            data={
                "username": username,
                "password": "password123",
                "csrf_token": csrf_token,
            },
        )
        assert response.status_code == 302
        response = client.get("/architecture")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "System Architecture" in html
        assert "Actual Processing Pipeline" in html
        assert "AI Slop vs. Engineered" in html
        image_paths = [
            "/static/images/evidence/old/old-login.webp",
            "/static/images/evidence/old/old-dashboard.webp",
            "/static/images/evidence/old/old-analytics.webp",
            "/static/images/evidence/current/current-login.webp",
            "/static/images/evidence/current/current-dashboard.webp",
            "/static/images/evidence/current/current-analytics.webp",
        ]
        for image_path in image_paths:
            assert image_path in html, f"Missing image reference: {image_path}"
            image_response = client.get(image_path)
            assert image_response.status_code == 200, (
                f"Image failed to load: {image_path}"
            )
            image_bytes = image_response.data
            assert (
                len(image_bytes) >= 12
                and image_bytes[:4] == b"RIFF"
                and image_bytes[8:12] == b"WEBP"
            ), f"Invalid WebP image data: {image_path}"
        client.post("/logout", data={"csrf_token": csrf_token})

def test_dashboard_loads_after_login(logged_client):
    assert logged_client.get("/").status_code == 200

def test_farmer_page_loads(logged_client):
    assert logged_client.get("/farmers/").status_code == 200


def test_csrf_rejects_post_without_token(client):
    response = client.post("/login", data={"username": "test", "password": "password"})
    assert response.status_code == 400


def test_logout_uses_csrf_protected_post_for_all_roles(app, client):
    from app.extensions import db
    from app.models import Farmer, User

    with app.app_context():
        farmer = Farmer(full_name="Logout Farm Owner")
        db.session.add(farmer)
        db.session.flush()
        users = [
            User(username="logout-admin", role="administrator"),
            User(username="logout-staff", role="staff"),
            User(
                username="logout-owner",
                role="farm_owner",
                farmer_id=farmer.id,
            ),
        ]
        for user in users:
            user.set_password("password123")
        usernames = [user.username for user in users]
        db.session.add_all(users)
        db.session.commit()

    for username in usernames:
        client.get("/login")
        with client.session_transaction() as session:
            csrf_token = session["_csrf_token"]
        response = client.post("/login", data={
            "username": username,
            "password": "password123",
            "csrf_token": csrf_token,
        })
        assert response.status_code == 302

        dashboard = client.get("/")
        assert dashboard.status_code == 200
        assert b'<form method="post" action="/logout"' in dashboard.data
        assert client.get("/logout").status_code == 405
        assert client.post("/logout").status_code == 400
        assert client.post(
            "/logout",
            data={"csrf_token": "invalid-token"},
        ).status_code == 400

        response = client.post("/logout", data={"csrf_token": csrf_token})
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")
        assert client.get("/").status_code == 302


def test_analytics_weighted_calculation_does_not_duplicate_farm_area(app):
    from app.extensions import db
    from app.models import (
        User, Farmer, Farm, Season, FarmRecord, InputCost
    )
    from app.services.analytics_service import build_analytics, build_season_summary

    with app.app_context():
        user = User(username="analytics-admin", role="administrator")
        user.set_password("test-password")
        db.session.add(user)

        farmer_a = Farmer(full_name="Farm A")
        farmer_b = Farmer(full_name="Farm B")
        db.session.add_all([farmer_a, farmer_b])
        db.session.flush()

        farm_a = Farm(name="A", area_hectares=2, farmer_id=farmer_a.id)
        farm_b = Farm(name="B", area_hectares=3, farmer_id=farmer_b.id)
        db.session.add_all([farm_a, farm_b])
        db.session.flush()

        season = Season(name="Wet Season", year=2026)
        db.session.add(season)
        db.session.flush()

        records = [
            FarmRecord(farm_id=farm_a.id, season_id=season.id,
                       rice_variety="Rc 1", harvested_kg=5000),
            FarmRecord(farm_id=farm_a.id, season_id=season.id,
                       rice_variety="Rc 1", harvested_kg=3000),
            FarmRecord(farm_id=farm_b.id, season_id=season.id,
                       rice_variety="Rc 2", harvested_kg=9000),
        ]
        db.session.add_all(records)
        db.session.flush()

        db.session.add_all([
            InputCost(record_id=records[0].id, category="Seed", amount=20000),
            InputCost(record_id=records[2].id, category="Fertilizer", amount=30000),
        ])
        db.session.commit()

        analytics = build_analytics(user)
        assert analytics["total_area"] == 5
        assert analytics["total_production"] == 17000
        assert analytics["total_production_tons"] == 17
        assert analytics["weighted_yield"] == 3400
        assert analytics["total_cost"] == 50000
        assert analytics["cost_per_hectare"] == 10000
        assert round(analytics["cost_per_kilogram"], 2) == 2.94
        summary = build_season_summary(user)
        assert summary[0]["harvest_kg"] == 17000
        assert summary[0]["average_yield"] == 3400
        assert summary[0]["total_cost"] == 50000


def test_analytics_zero_production_has_zero_yield_and_cost_per_kilogram(app):
    from app.extensions import db
    from app.models import Farmer, Farm, Season, FarmRecord
    from app.services.analytics_service import build_analytics, build_season_summary

    with app.app_context():
        farmer = Farmer(full_name="Zero Farmer")
        db.session.add(farmer)
        db.session.flush()
        farm = Farm(name="Zero Field", area_hectares=2, farmer_id=farmer.id)
        season = Season(name="Zero Season", year=2026)
        db.session.add_all([farm, season])
        db.session.flush()
        db.session.add(FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety="Zero",
            harvested_kg=0,
        ))
        db.session.commit()

        analytics = build_analytics()
        assert analytics["has_data"] is True
        assert analytics["total_area"] == 2
        assert analytics["total_production"] == 0
        assert analytics["weighted_yield"] == 0
        assert analytics["cost_per_kilogram"] == 0
        assert build_season_summary()[0]["average_yield"] == 0


def test_create_admin_cli_prompts_and_does_not_overwrite_accounts(app):
    from app.extensions import db
    from app.models import User

    runner = app.test_cli_runner()
    result = runner.invoke(
        args=["create-admin"],
        input="bootstrap-admin\nLongTestPassword123!\nLongTestPassword123!\n",
    )
    assert result.exit_code == 0
    assert "Administrator account created." in result.output
    assert "LongTestPassword123!" not in result.output

    with app.app_context():
        user = User.query.filter_by(username="bootstrap-admin").one()
        original_hash = user.password_hash
        assert user.role == "administrator"
        assert user.check_password("LongTestPassword123!")

    duplicate = runner.invoke(
        args=["create-admin"],
        input="bootstrap-admin\n",
    )
    assert duplicate.exit_code != 0
    with app.app_context():
        assert User.query.filter_by(username="bootstrap-admin").one().password_hash == original_hash


def test_production_configuration_requires_secret_and_hardens_cookies():
    import pytest
    from app import create_app

    class MissingProductionSecret:
        ENVIRONMENT = "production"
        SECRET_KEY = None
        SQLALCHEMY_DATABASE_URI = "sqlite://"

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(MissingProductionSecret)

    class ProductionConfig:
        ENVIRONMENT = "production"
        SECRET_KEY = "x" * 40
        SQLALCHEMY_DATABASE_URI = "sqlite://"

    app = create_app(ProductionConfig)
    assert app.config["DEBUG"] is False
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_debug_mode_is_limited_to_local_development():
    from app import create_app

    class DevelopmentConfig:
        ENVIRONMENT = "development"
        DEBUG = True
        SECRET_KEY = "development-test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite://"

    class ProductionConfig:
        ENVIRONMENT = "production"
        DEBUG = True
        SECRET_KEY = "p" * 40
        SQLALCHEMY_DATABASE_URI = "sqlite://"

    class StagingConfig:
        ENVIRONMENT = "staging"
        DEBUG = True
        SECRET_KEY = "staging-test-secret"
        SQLALCHEMY_DATABASE_URI = "sqlite://"

    assert create_app(DevelopmentConfig).config["DEBUG"] is True
    assert create_app(ProductionConfig).config["DEBUG"] is False
    assert create_app(StagingConfig).config["DEBUG"] is False


def test_farm_owner_analytics_is_isolated(app):
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord
    from app.services.analytics_service import build_analytics

    with app.app_context():
        farmer_a = Farmer(full_name="Owner A")
        farmer_b = Farmer(full_name="Owner B")
        db.session.add_all([farmer_a, farmer_b])
        db.session.flush()
        farm_a = Farm(name="A", area_hectares=2, farmer_id=farmer_a.id)
        farm_b = Farm(name="B", area_hectares=3, farmer_id=farmer_b.id)
        db.session.add_all([farm_a, farm_b])
        db.session.flush()
        season = Season(name="Wet", year=2026)
        db.session.add(season)
        db.session.flush()
        db.session.add_all([
            FarmRecord(farm_id=farm_a.id, season_id=season.id,
                       rice_variety="A", harvested_kg=8000),
            FarmRecord(farm_id=farm_b.id, season_id=season.id,
                       rice_variety="B", harvested_kg=9000),
        ])
        owner = User(username="owner-a", role="farm_owner", farmer_id=farmer_a.id)
        owner.set_password("test-password")
        db.session.add(owner)
        db.session.commit()

        analytics = build_analytics(owner)
        assert analytics["total_area"] == 2
        assert analytics["total_production"] == 8000


def test_dashboard_and_sidebar_refinement(logged_client):
    dashboard = logged_client.get("/")
    assert dashboard.status_code == 200
    html = dashboard.get_data(as_text=True)
    assert "Farm area" in html
    assert "Weighted yield" in html
    assert "Recent notifications" not in html
    assert "Gmail" not in html

    base_text = logged_client.get("/").get_data(as_text=True)
    assert "Import CSV" not in base_text
    assert "Export CSV" not in base_text
    assert "System Settings" not in base_text


def test_login_and_cost_layout(app, client):
    login_html = client.get("/login").get_data(as_text=True)
    assert "PalayTrack" in login_html
    assert "Rice Farm Records" in login_html

    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord, InputCost
    with app.app_context():
        admin = User(username="layout-admin", role="administrator")
        admin.set_password("password123")
        db.session.add(admin)
        db.session.flush()
        farmer = Farmer(full_name="Layout Farmer")
        db.session.add(farmer)
        db.session.flush()
        farm = Farm(name="Layout Field", area_hectares=2, farmer_id=farmer.id)
        db.session.add(farm)
        db.session.flush()
        season = Season(name="Wet", year=2026)
        db.session.add(season)
        db.session.flush()
        record = FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety="Test Variety",
            harvested_kg=4000,
        )
        db.session.add(record)
        db.session.flush()
        db.session.add(InputCost(
            record_id=record.id,
            category="Other",
            amount=12345678.9,
        ))
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post(
        "/login",
        data={
            "username": "layout-admin",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )

    response = client.get("/records/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Harvest Records" in html
    assert "Recorded harvests" in html
    assert "Save cost" in html
    assert "Amount (₱)" in html
    assert "₱12,345,678.90" in html


def test_farm_owner_dashboard_and_notifications(app, client):
    from app.extensions import db
    from app.models import User, Farmer, Farm, Notification

    with app.app_context():
        owner_farmer = Farmer(full_name="Owner One")
        other_farmer = Farmer(full_name="Owner Two")
        db.session.add_all([owner_farmer, other_farmer])
        db.session.flush()
        owner_farm = Farm(
            name="Owner Field",
            area_hectares=2,
            farmer_id=owner_farmer.id,
        )
        other_farm = Farm(
            name="Other Field",
            area_hectares=3,
            farmer_id=other_farmer.id,
        )
        db.session.add_all([owner_farm, other_farm])
        owner = User(
            username="owner-dashboard",
            role="farm_owner",
            farmer_id=owner_farmer.id,
        )
        owner.set_password("password123")
        unlinked = User(username="unlinked-owner", role="farm_owner")
        unlinked.set_password("password123")
        db.session.add_all([owner, unlinked])
        db.session.flush()
        db.session.add_all([
            Notification(
                target_user_id=owner.id,
                title="Personal owner notice",
                message="For owner",
            ),
            Notification(
                target_role="farm_owner",
                farm_id=owner_farm.id,
                title="Owner farm notice",
                message="For owner farm",
            ),
            Notification(
                target_role="farm_owner",
                farm_id=other_farm.id,
                title="Other farm notice",
                message="For another farm",
            ),
            Notification(
                title="Global notice",
                message="Everyone",
            ),
        ])
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    response = client.post(
        "/login",
        data={
            "username": "owner-dashboard",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )
    assert response.status_code == 302
    assert client.get("/").status_code == 200

    notifications = client.get("/notifications/")
    assert notifications.status_code == 200
    html = notifications.get_data(as_text=True)
    assert "Personal owner notice" in html
    assert "Owner farm notice" in html
    assert "Global notice" in html
    assert "Other farm notice" not in html


def test_unlinked_farm_owner_dashboard_is_safe(app, client):
    from app.extensions import db
    from app.models import User
    with app.app_context():
        owner = User(username="no-linked-farm", role="farm_owner")
        owner.set_password("password123")
        db.session.add(owner)
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post(
        "/login",
        data={
            "username": "no-linked-farm",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )
    assert client.get("/").status_code == 200


def test_season_details_filters_records_by_season_and_owner(app, client):
    from app.extensions import db
    from app.models import (
        User, Farmer, Farm, Season, FarmRecord, InputCost
    )

    with app.app_context():
        owner_farmer = Farmer(full_name="Season Owner")
        other_farmer = Farmer(full_name="Other Season Owner")
        db.session.add_all([owner_farmer, other_farmer])
        db.session.flush()
        owner_farm = Farm(
            name="Owner Season Field",
            area_hectares=2,
            farmer_id=owner_farmer.id,
        )
        other_farm = Farm(
            name="Other Season Field",
            area_hectares=3,
            farmer_id=other_farmer.id,
        )
        db.session.add_all([owner_farm, other_farm])
        db.session.flush()
        selected_season = Season(name="Selected Season", year=2026)
        other_season = Season(name="Other Season", year=2025)
        db.session.add_all([selected_season, other_season])
        db.session.flush()
        owner_record = FarmRecord(
            farm_id=owner_farm.id,
            season_id=selected_season.id,
            rice_variety="Owner Variety",
            harvested_kg=8000,
        )
        other_record = FarmRecord(
            farm_id=other_farm.id,
            season_id=selected_season.id,
            rice_variety="Other Variety",
            harvested_kg=9000,
        )
        wrong_season_record = FarmRecord(
            farm_id=owner_farm.id,
            season_id=other_season.id,
            rice_variety="Wrong Season Variety",
            harvested_kg=1000,
        )
        db.session.add_all([owner_record, other_record, wrong_season_record])
        db.session.flush()
        db.session.add(InputCost(
            record_id=owner_record.id,
            category="Fertilizer",
            amount=20000,
        ))
        owner = User(
            username="season-owner",
            role="farm_owner",
            farmer_id=owner_farmer.id,
        )
        owner.set_password("password123")
        db.session.add(owner)
        db.session.commit()
        selected_season_id = selected_season.id

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post(
        "/login",
        data={
            "username": "season-owner",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )

    response = client.get(f"/seasons/{selected_season_id}")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Owner Variety" in html
    assert "Other Variety" not in html
    assert "Wrong Season Variety" not in html
    assert "8,000.00 kg" in html
    assert "₱20,000.00" in html


def test_admin_and_staff_dashboards_load(app, client):
    from app.extensions import db
    from app.models import User

    with app.app_context():
        admin = User(username="role-admin", role="administrator")
        admin.set_password("password123")
        staff = User(username="role-staff", role="staff")
        staff.set_password("password123")
        db.session.add_all([admin, staff])
        db.session.commit()

    for username in ("role-admin", "role-staff"):
        client.get("/login")
        with client.session_transaction() as session:
            csrf_token = session["_csrf_token"]
        client.post(
            "/login",
            data={
                "username": username,
                "password": "password123",
                "csrf_token": csrf_token,
            },
        )
        assert client.get("/").status_code == 200
        assert client.get("/analytics/").status_code == 200
        client.post("/logout", data={"csrf_token": csrf_token})


def test_empty_season_details(app, client):
    from app.extensions import db
    from app.models import User, Season

    with app.app_context():
        admin = User(username="empty-season-admin", role="administrator")
        admin.set_password("password123")
        season = Season(name="Empty Season", year=2026)
        db.session.add_all([admin, season])
        db.session.commit()
        season_id = season.id

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post(
        "/login",
        data={
            "username": "empty-season-admin",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )
    response = client.get(f"/seasons/{season_id}")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "No harvest records exist for this season." in html


def test_server_generation_invalidation(app, client):
    from app.extensions import db
    from app.models import User

    with app.app_context():
        user = User(username="generation-user", role="administrator")
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post(
        "/login",
        data={
            "username": "generation-user",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )
    assert client.get("/").status_code == 200
    assert client.get("/").status_code == 200

    app.config["SESSION_GENERATION"] = "changed-generation"
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    assert client.get("/").status_code == 302

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post(
        "/login",
        data={
            "username": "generation-user",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )
    assert client.get("/").status_code == 200


def test_login_show_password_control(client):
    response = client.get("/login")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'id="passwordToggle"' in html
    assert 'aria-label="Show password"' in html
    assert 'type="password"' in html
    assert "passwordToggle" in html


def test_dashboard_has_no_recent_updates(logged_client):
    html = logged_client.get("/").get_data(as_text=True)
    assert "Recent Updates" not in html
    assert "Recent notifications" not in html


def test_harvest_records_table_search_filter_and_pagination(app, client):
    from datetime import date, timedelta
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord, InputCost
    with app.app_context():
        admin = User(username="harvest-admin", role="administrator")
        admin.set_password("password123")
        db.session.add(admin)
        farmer = Farmer(full_name="Harvest Farmer Alpha")
        other_farmer = Farmer(full_name="Harvest Farmer Beta")
        db.session.add_all([farmer, other_farmer])
        db.session.flush()
        farm = Farm(
            name="Harvest Field Alpha",
            location="North District",
            area_hectares=2,
            farmer_id=farmer.id,
        )
        other_farm = Farm(
            name="Harvest Field Beta",
            area_hectares=3,
            farmer_id=other_farmer.id,
        )
        db.session.add_all([farm, other_farm])
        db.session.flush()
        season = Season(name="Wet Season", year=2026)
        other_season = Season(name="Dry Season", year=2025)
        db.session.add_all([season, other_season])
        db.session.flush()
        primary_record = FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety="Rc Gold",
            harvested_kg=5000,
            harvest_date=date(2026, 3, 14),
            notes="Northern fertilizer check",
        )
        records = [primary_record]
        for index in range(10):
            records.append(FarmRecord(
                farm_id=farm.id,
                season_id=other_season.id,
                rice_variety=f"Field Variety {index}",
                harvested_kg=1000 + index,
                harvest_date=date(2025, 1, 1) + timedelta(days=index),
            ))
        records.append(FarmRecord(
            farm_id=other_farm.id,
            season_id=season.id,
            rice_variety="Outside Variety",
            harvested_kg=9000,
            harvest_date=date(2024, 8, 20),
            notes="Outside farm notes",
        ))
        db.session.add_all(records)
        db.session.flush()
        db.session.add(InputCost(
            record_id=primary_record.id,
            category="Seeds",
            description="Certified seed lot",
            amount=2500,
        ))
        db.session.commit()
        farm_id = farm.id
        season_id = season.id

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "harvest-admin",
        "password": "password123",
        "csrf_token": csrf_token,
    })

    response = client.get("/records/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "12 records" in html
    assert "Showing 1-10 of 12" in html
    assert "Outside Variety" in html
    assert "Field Variety 9" in html
    assert "Field Variety 0" not in html
    assert "Save cost" in html
    assert "Export CSV" in html

    response = client.get("/records/?q=Harvest%20Field%20Alpha")
    assert "11 records" in response.get_data(as_text=True)
    assert "Outside Variety" not in response.get_data(as_text=True)

    for query, expected, total in (
        ("q=Harvest%20Farmer%20Alpha", "Field Variety 9", "11 records"),
        ("q=North%20District", "Field Variety 9", "11 records"),
        ("q=Wet%20Season", "Outside Variety", "2 records"),
        ("q=2026", "Outside Variety", "2 records"),
        ("q=2026-03-14", "Rc Gold", "1 record"),
        ("q=Northern%20fertilizer", "Rc Gold", "1 record"),
        ("q=Certified%20seed", "Rc Gold", "1 record"),
        ("q=5000", "Rc Gold", "1 record"),
    ):
        response = client.get(f"/records/?{query}")
        assert response.status_code == 200
        response_html = response.get_data(as_text=True)
        assert expected in response_html, query
        assert total in response_html, query

    filtered = client.get(
        f"/records/?q=Rc%20Gold&farm_id={farm_id}&season_id={season_id}"
    )
    filtered_html = filtered.get_data(as_text=True)
    assert "1 record" in filtered_html
    assert 'value="Rc Gold"' in filtered_html
    assert f"farm_id={farm_id}" in filtered_html
    assert f"season_id={season_id}" in filtered_html
    assert (
        f'href="/records/?farm_id={farm_id}&amp;season_id={season_id}'
        '&amp;sort=newest"'
    ) in filtered_html
    assert "Outside Variety" not in filtered_html
    assert 'placeholder="Search harvest records..."' in filtered_html

    empty = client.get("/records/?q=No%20matching%20harvest")
    empty_html = empty.get_data(as_text=True)
    assert "0 records" in empty_html
    assert "No harvest records found." in empty_html

    owner_results = client.get("/records/?q=Harvest%20Field%20Alpha")
    assert "Showing 1-10 of 11" in owner_results.get_data(as_text=True)
    next_page = client.get(
        f"/records/?q=Harvest%20Field%20Alpha&farm_id={farm_id}"
        "&sort=oldest&page=2"
    )
    next_html = next_page.get_data(as_text=True)
    assert "Showing 11-11 of 11" in next_html
    assert "Field Variety 9" in next_html
    assert "Outside Variety" not in next_html

    largest = client.get(
        f"/records/?farm_id={farm_id}&sort=harvest_desc"
    ).get_data(as_text=True)
    assert largest.index("Rc Gold") < largest.index("Field Variety 9")


def test_harvest_records_access_is_role_scoped(app, client):
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord

    with app.app_context():
        owner_farmer = Farmer(full_name="Scoped Owner")
        other_farmer = Farmer(full_name="Unrelated Farmer")
        db.session.add_all([owner_farmer, other_farmer])
        db.session.flush()
        owner_farm = Farm(
            name="Scoped Owner Field",
            area_hectares=2,
            farmer_id=owner_farmer.id,
        )
        other_farm = Farm(
            name="Private Other Field",
            area_hectares=3,
            farmer_id=other_farmer.id,
        )
        db.session.add_all([owner_farm, other_farm])
        db.session.flush()
        season = Season(name="Scope Season", year=2026)
        db.session.add(season)
        db.session.flush()
        db.session.add_all([
            FarmRecord(
                farm_id=owner_farm.id,
                season_id=season.id,
                rice_variety="Owner Harvest",
                harvested_kg=1000,
            ),
            FarmRecord(
                farm_id=other_farm.id,
                season_id=season.id,
                rice_variety="Private Harvest",
                harvested_kg=2000,
            ),
        ])
        users = [
            User(username="scope-admin", role="administrator"),
            User(username="scope-staff", role="staff"),
            User(
                username="scope-owner",
                role="farm_owner",
                farmer_id=owner_farmer.id,
            ),
        ]
        for user in users:
            user.set_password("password123")
        db.session.add_all(users)
        db.session.commit()

    def login_as(test_client, username):
        test_client.get("/login")
        with test_client.session_transaction() as session:
            csrf_token = session["_csrf_token"]
        response = test_client.post("/login", data={
            "username": username,
            "password": "password123",
            "csrf_token": csrf_token,
        })
        assert response.status_code == 302
        return csrf_token

    csrf_token = login_as(client, "scope-admin")
    admin_html = client.get("/records/").get_data(as_text=True)
    assert "2 records" in admin_html
    assert "Private Harvest" in admin_html

    client.post("/logout", data={"csrf_token": csrf_token})
    csrf_token = login_as(client, "scope-staff")
    staff_html = client.get("/records/?q=Private%20Harvest").get_data(as_text=True)
    assert "1 record" in staff_html
    assert "Private Harvest" in staff_html

    client.post("/logout", data={"csrf_token": csrf_token})
    login_as(client, "scope-owner")
    owner_html = client.get("/records/").get_data(as_text=True)
    assert "1 record" in owner_html
    assert "Owner Harvest" in owner_html
    assert "Private Harvest" not in owner_html
    hidden_search = client.get(
        "/records/?q=Private%20Other%20Field"
    ).get_data(as_text=True)
    assert "0 records" in hidden_search
    assert "Private Harvest" not in hidden_search

def test_login_has_no_visible_image_license_overlay(client):
    html = client.get("/login").get_data(as_text=True)
    assert "Image license: Unsplash License" not in html
    assert "login-image-license" not in html
    assert 'aria-label="Show password"' in html


def test_analytics_actions_reset_and_apply(app, client):
    from app.extensions import db
    from app.models import User
    with app.app_context():
        admin = User(username="analytics-admin-2", role="administrator")
        admin.set_password("password123")
        db.session.add(admin)
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "analytics-admin-2",
        "password": "password123",
        "csrf_token": csrf_token,
    })

    response = client.get("/analytics/?farm_id=999&season_id=999&crop_year=2026")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "No records available" in html
    assert 'class="analytics-actions"' in html
    assert ">Apply<" in html
    assert ">Reset<" in html


def test_analytics_filters_and_reset_update_actual_results(app, client):
    from datetime import date
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord, InputCost

    with app.app_context():
        admin = User(username="analytics-filter-admin", role="administrator")
        admin.set_password("password123")
        farmer_a = Farmer(full_name="Filter Farmer A")
        farmer_b = Farmer(full_name="Filter Farmer B")
        db.session.add_all([admin, farmer_a, farmer_b])
        db.session.flush()
        farm_a = Farm(name="Filter Farm A", area_hectares=2, farmer_id=farmer_a.id)
        farm_b = Farm(name="Filter Farm B", area_hectares=3, farmer_id=farmer_b.id)
        wet = Season(name="Wet Season", year=2025)
        dry = Season(name="Dry Season", year=2026)
        db.session.add_all([farm_a, farm_b, wet, dry])
        db.session.flush()
        records = [
            FarmRecord(
                farm_id=farm_a.id,
                season_id=wet.id,
                rice_variety="Wet Variety",
                harvested_kg=5000,
                harvest_date=date(2025, 6, 10),
            ),
            FarmRecord(
                farm_id=farm_a.id,
                season_id=dry.id,
                rice_variety="Dry Farm A",
                harvested_kg=3000,
                harvest_date=date(2026, 3, 10),
            ),
            FarmRecord(
                farm_id=farm_b.id,
                season_id=dry.id,
                rice_variety="Dry Farm B",
                harvested_kg=9000,
                harvest_date=date(2026, 4, 10),
            ),
        ]
        db.session.add_all(records)
        db.session.flush()
        db.session.add_all([
            InputCost(record_id=records[0].id, category="Seeds", amount=1200),
            InputCost(record_id=records[1].id, category="Fertilizer", amount=800),
            InputCost(record_id=records[2].id, category="Labor", amount=3000),
        ])
        db.session.commit()
        farm_id = farm_a.id
        season_id = dry.id

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "analytics-filter-admin",
        "password": "password123",
        "csrf_token": csrf_token,
    })

    response = client.get(
        f"/analytics/?farm_id={farm_id}&season_id={season_id}&crop_year=2026"
        "&start_date=2026-03-01&end_date=2026-03-31"
    )
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "3,000.00" in html
    assert "1,500.00" in html
    assert "₱800.00 total" in html
    assert "17,000.00" not in html
    assert f'value="{farm_id}" selected' in html
    assert f'value="{season_id}" selected' in html
    assert 'href="/analytics/"' in html

    reset = client.get("/analytics/")
    reset_html = reset.get_data(as_text=True)
    assert "17,000.00" in reset_html
    assert "3,400.00" in reset_html
    assert "₱5,000.00 total" in reset_html

    invalid = client.get(
        "/analytics/?farm_id=bad&season_id=bad&crop_year=not-a-year"
    )
    invalid_html = invalid.get_data(as_text=True)
    assert invalid.status_code == 200
    assert "Invalid farm filter." in invalid_html
    assert "Invalid season filter." in invalid_html
    assert "Invalid crop year filter." in invalid_html


def test_csv_export_and_import_preserve_existing_records(app, client):
    import io
    from datetime import date
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord, InputCost

    with app.app_context():
        admin = User(username="csv-admin", role="administrator")
        admin.set_password("password123")
        farmer = Farmer(full_name="CSV Farmer")
        db.session.add_all([admin, farmer])
        db.session.flush()
        farm = Farm(name="CSV Farm", location="CSV District", area_hectares=2, farmer_id=farmer.id)
        season = Season(name="Wet Season", year=2026)
        db.session.add_all([farm, season])
        db.session.flush()
        record = FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety="CSV Variety",
            planting_date=date(2026, 1, 1),
            harvest_date=date(2026, 4, 1),
            harvested_kg=4000,
        )
        db.session.add(record)
        db.session.commit()
        record_id = record.id

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "csv-admin",
        "password": "password123",
        "csrf_token": csrf_token,
    })

    exported = client.get("/reports/csv")
    assert exported.status_code == 200
    assert "CSV Variety" in exported.get_data(as_text=True)
    assert exported.mimetype == "text/csv"

    duplicate_csv = (
        "Farmer,Farm,Location,Area (ha),Season,Year,Rice variety,"
        "Planting date,Harvest date,Harvest (kg),Input cost (PHP)\n"
        "CSV Farmer,CSV Farm,CSV District,2,Wet Season,2026,CSV Variety,"
        "2026-01-01,2026-04-01,4000,0\n"
    ).encode("utf-8")
    duplicate = client.post(
        "/reports/import",
        data={
            "csrf_token": csrf_token,
            "file": (io.BytesIO(duplicate_csv), "duplicate.csv"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Import cancelled. No records were added." in duplicate.get_data(as_text=True)

    nonfinite_csv = duplicate_csv.replace(b"4000,0", b"nan,0")
    invalid = client.post(
        "/reports/import",
        data={
            "csrf_token": csrf_token,
            "file": (io.BytesIO(nonfinite_csv), "invalid.csv"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Import cancelled. No records were added." in invalid.get_data(as_text=True)
    with app.app_context():
        assert FarmRecord.query.count() == 1
        assert db.session.get(FarmRecord, record_id) is not None
        assert InputCost.query.count() == 0


def test_cost_add_rejects_nonfinite_amount(app, client):
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord, InputCost

    with app.app_context():
        admin = User(username="cost-validation-admin", role="administrator")
        admin.set_password("password123")
        farmer = Farmer(full_name="Cost Validation Farmer")
        db.session.add_all([admin, farmer])
        db.session.flush()
        farm = Farm(name="Cost Validation Field", area_hectares=1, farmer_id=farmer.id)
        season = Season(name="Validation Season", year=2026)
        db.session.add_all([farm, season])
        db.session.flush()
        record = FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety="Validation Variety",
            harvested_kg=1,
        )
        db.session.add(record)
        db.session.commit()
        record_id = record.id

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "cost-validation-admin",
        "password": "password123",
        "csrf_token": csrf_token,
    })
    response = client.post(
        f"/records/{record_id}/cost",
        data={
            "csrf_token": csrf_token,
            "category": "Seeds",
            "amount": "nan",
        },
    )
    assert response.status_code == 302
    with app.app_context():
        assert InputCost.query.count() == 0


def test_csv_import_creates_missing_related_entities_and_accepts_semicolon_and_local_dates(app, client):
    import io
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord, InputCost

    with app.app_context():
        admin = User(username="import-create-admin", role="administrator")
        admin.set_password("password123")
        db.session.add(admin)
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "import-create-admin", "password": "password123",
        "csrf_token": csrf_token,
    })

    content = (
        "\ufeffFarmer;Farm;Location;Area (ha);Season;Year;Rice variety;"
        "Planting date;Harvest date;Harvest (kg);Input cost (PHP)\n"
        "New Farmer;North Field;San Isidro;2.5;Dry Season;2026;NSIC Rc 222;"
        "15/06/2026;10/10/2026;12,500;35,000\n"
    ).encode("utf-8")
    response = client.post(
        "/reports/import",
        data={"csrf_token": csrf_token, "file": (io.BytesIO(content), "new-records.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Successfully imported 1 harvest record" in response.get_data(as_text=True)
    with app.app_context():
        farmer = Farmer.query.filter_by(full_name="New Farmer").one()
        farm = Farm.query.filter_by(name="North Field", farmer_id=farmer.id).one()
        season = Season.query.filter_by(name="Dry Season", year=2026).one()
        record = FarmRecord.query.filter_by(farm_id=farm.id, season_id=season.id).one()
        assert record.rice_variety == "NSIC Rc 222"
        assert record.harvested_kg == 12500
        assert record.planting_date.isoformat() == "2026-06-15"
        assert record.harvest_date.isoformat() == "2026-10-10"
        assert InputCost.query.filter_by(record_id=record.id).one().amount == 35000


def test_export_format_selector_endpoints_return_expected_formats(app, client):
    from app.extensions import db
    from app.models import User

    with app.app_context():
        admin = User(username="export-format-admin", role="administrator")
        admin.set_password("password123")
        db.session.add(admin)
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "export-format-admin", "password": "password123",
        "csrf_token": csrf_token,
    })

    csv_response = client.get("/reports/export?format=csv")
    xlsx_response = client.get("/reports/export?format=xlsx")
    json_response = client.get("/reports/export?format=json")
    print_response = client.get("/reports/export?format=print")
    pdf_response = client.get("/reports/export?format=pdf")
    legacy_response = client.get("/reports/csv")
    assert csv_response.mimetype == "text/csv"
    assert xlsx_response.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert json_response.mimetype == "application/json"
    assert b"Print / Save as PDF" in print_response.data
    assert pdf_response.mimetype == "application/pdf"
    assert pdf_response.data.startswith(b"%PDF")
    assert legacy_response.mimetype == "text/csv"


def test_analytics_includes_rice_variety_breakdowns(app):
    from app.extensions import db
    from app.models import Farmer, Farm, Season, FarmRecord
    from app.services.analytics_service import build_analytics

    with app.app_context():
        farmer = Farmer(full_name="Variety Analytics Farmer")
        db.session.add(farmer)
        db.session.flush()
        farm = Farm(name="Variety Analytics Field", area_hectares=2, farmer_id=farmer.id)
        season = Season(name="Wet Season", year=2026)
        db.session.add_all([farm, season])
        db.session.flush()
        db.session.add_all([
            FarmRecord(farm_id=farm.id, season_id=season.id, rice_variety="NSIC Rc 222", harvested_kg=6000),
            FarmRecord(farm_id=farm.id, season_id=season.id, rice_variety="NSIC Rc 160", harvested_kg=4000),
        ])
        db.session.commit()
        analytics = build_analytics()
        assert {item["variety"] for item in analytics["variety_summary"]} == {"NSIC Rc 222", "NSIC Rc 160"}
        assert len(analytics["season_variety_summary"]) == 2
        assert len(analytics["farm_variety_summary"]) == 2
        assert len(analytics["trend_by_variety"]) == 2


def test_xlsx_import_accepts_excel_workbook_and_creates_related_records(app, client):
    import io
    from datetime import datetime
    from openpyxl import Workbook
    from app.extensions import db
    from app.models import User, Farmer, Farm, Season, FarmRecord

    with app.app_context():
        admin = User(username="xlsx-import-admin", role="administrator")
        admin.set_password("password123")
        db.session.add(admin)
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "xlsx-import-admin", "password": "password123",
        "csrf_token": csrf_token,
    })

    workbook = Workbook()
    sheet = workbook.active
    sheet.append([
        "Farmer", "Farm", "Location", "Area (ha)", "Season", "Year",
        "Rice variety", "Planting date", "Harvest date", "Harvest (kg)",
        "Input cost (PHP)",
    ])
    sheet.append([
        "Excel Farmer", "Excel Field", "San Manuel", 1.75, "Wet Season", 2026,
        "NSIC Rc 160", datetime(2026, 6, 1), datetime(2026, 10, 1), 8250, 18500,
    ])
    output = io.BytesIO()
    workbook.save(output)
    response = client.post(
        "/reports/import",
        data={"csrf_token": csrf_token, "file": (io.BytesIO(output.getvalue()), "records.xlsx")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Successfully imported 1 harvest record" in response.get_data(as_text=True)
    with app.app_context():
        farmer = Farmer.query.filter_by(full_name="Excel Farmer").one()
        farm = Farm.query.filter_by(name="Excel Field", farmer_id=farmer.id).one()
        season = Season.query.filter_by(name="Wet Season", year=2026).one()
        record = FarmRecord.query.filter_by(farm_id=farm.id, season_id=season.id).one()
        assert record.rice_variety == "NSIC Rc 160"
        assert record.harvested_kg == 8250


def test_csv_import_accepts_comma_grouped_numbers_in_comma_delimited_rows(app, client):
    import io
    from app.extensions import db
    from app.models import User, FarmRecord

    with app.app_context():
        admin = User(username="grouped-number-import-admin", role="administrator")
        admin.set_password("password123")
        db.session.add(admin)
        db.session.commit()

    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login", data={
        "username": "grouped-number-import-admin", "password": "password123",
        "csrf_token": csrf_token,
    })
    content = (
        "Farmer,Farm,Location,Area (ha),Season,Year,Rice variety,Planting date,Harvest date,Harvest (kg),Input cost (PHP)\n"
        "Grouped Farmer,Grouped Field,Tarlac,2.5,Dry Season,2026,NSIC Rc 222,2026-06-15,2026-10-10,12,500,35,000\n"
    ).encode("utf-8")
    response = client.post(
        "/reports/import",
        data={"csrf_token": csrf_token, "file": (io.BytesIO(content), "grouped.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Successfully imported 1 harvest record" in response.get_data(as_text=True)
    with app.app_context():
        record = FarmRecord.query.one()
        assert record.harvested_kg == 12500
        assert round(record.total_cost, 2) == 35000
