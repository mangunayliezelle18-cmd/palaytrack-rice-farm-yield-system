import pytest

from app.extensions import db
from app.models import User, Farmer, Farm, Season, FarmRecord


def csrf_headers(client):
    with client.session_transaction() as session:
        token = session["_csrf_token"]
    return {"X-CSRFToken": token}

def set_user_role(client, role, farmer_id=None):
    with client.session_transaction() as session:
        user_id = session.get("_user_id")

    assert user_id is not None, "Test client is not logged in."

    user = db.session.get(User, int(user_id))
    assert user is not None, "Logged-in test user was not found."

    user.role = role
    user.farmer_id = farmer_id
    db.session.commit()

    db.session.expire_all()

    refreshed_user = db.session.get(User, int(user_id))

    assert refreshed_user.role == role
    assert refreshed_user.farmer_id == farmer_id

def create_test_data():
    farmer = Farmer(full_name="Test Farmer")
    db.session.add(farmer)
    db.session.flush()

    farm = Farm(
        name="Test Farm",
        location="Tarlac",
        area_hectares=2.0,
        farmer_id=farmer.id,
    )
    season = Season(name="Wet Season", year=2026)
    db.session.add_all([farm, season])
    db.session.commit()

    return farmer, farm, season


def valid_payload(farm_id, season_id):
    return {
        "farm_id": farm_id,
        "season_id": season_id,
        "rice_variety": "NSIC Rc 222",
        "harvested_kg": 5000,
        "planting_date": "2026-06-01",
        "harvest_date": "2026-10-01",
        "notes": "API test record",
    }


def test_api_records_requires_login(client):
    response = client.get("/api/records")
    assert response.status_code == 401


def test_api_list_records_returns_json(logged_client, app):
    with app.app_context():
        farmer, farm, season = create_test_data()
        db.session.add(FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety="NSIC Rc 222",
            harvested_kg=5000,
        ))
        db.session.commit()

    response = logged_client.get("/api/records")

    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["count"] == 1
    assert body["data"][0]["rice_variety"] == "NSIC Rc 222"


def test_api_get_missing_record_returns_404(logged_client):
    response = logged_client.get("/api/records/9999")
    assert response.status_code == 404
    assert response.get_json()["success"] is False


def test_api_create_record_success(logged_client, app):
    with app.app_context():
        set_user_role(logged_client, "staff")
        farmer, farm, season = create_test_data()
        payload = valid_payload(farm.id, season.id)

    response = logged_client.post(
        "/api/records",
        json=payload,
        headers=csrf_headers(logged_client),
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["rice_variety"] == "NSIC Rc 222"
    assert body["data"]["harvested_kg"] == 5000


def test_api_create_record_rejects_invalid_payload(logged_client, app):
    with app.app_context():
        set_user_role(logged_client, "staff")

    response = logged_client.post(
        "/api/records",
        json={"farm_id": 1},
        headers=csrf_headers(logged_client),
    )

    assert response.status_code == 400
    assert response.get_json()["success"] is False


def test_api_viewer_cannot_create_record(logged_client, app):
    with app.app_context():
        set_user_role(logged_client, "viewer")

    response = logged_client.post(
        "/api/records",
        json={},
        headers=csrf_headers(logged_client),
    )

    assert response.status_code == 403


def test_api_farm_owner_sees_only_own_records(logged_client, app):
    with app.app_context():
        farmer_one, farm_one, season = create_test_data()

        farmer_two = Farmer(full_name="Other Farmer")
        db.session.add(farmer_two)
        db.session.flush()

        farm_two = Farm(
            name="Other Farm",
            location="Pangasinan",
            area_hectares=1.5,
            farmer_id=farmer_two.id,
        )
        db.session.add(farm_two)
        db.session.flush()

        db.session.add_all([
            FarmRecord(
                farm_id=farm_one.id,
                season_id=season.id,
                rice_variety="Variety A",
                harvested_kg=1000,
            ),
            FarmRecord(
                farm_id=farm_two.id,
                season_id=season.id,
                rice_variety="Variety B",
                harvested_kg=2000,
            ),
        ])
        db.session.commit()

        set_user_role(logged_client, "farm_owner", farmer_one.id)

    response = logged_client.get("/api/records")

    assert response.status_code == 200
    body = response.get_json()
    assert body["count"] == 1
    assert body["data"][0]["rice_variety"] == "Variety A"


def test_api_create_record_rejects_non_json(logged_client, app):
    with app.app_context():
        set_user_role(logged_client, "staff")

    response = logged_client.post(
        "/api/records",
        data="not json",
        headers=csrf_headers(logged_client),
        content_type="text/plain",
    )

    assert response.status_code == 415
    assert response.get_json()["success"] is False

