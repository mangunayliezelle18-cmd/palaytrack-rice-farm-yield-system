
import pytest

from app import create_app
from app.extensions import db


class TestConfig:
    TESTING = True
    SECRET_KEY = "test"
    SQLALCHEMY_TRACK_MODIFICATIONS = False


@pytest.fixture
def app(tmp_path):
    database_file = tmp_path / "test.db"

    class TemporaryTestConfig(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{database_file.as_posix()}"

    app = create_app(TemporaryTestConfig)

    with app.app_context():
        db.drop_all()
        db.create_all()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def logged_client(app, client):
    from app.models import User

    with app.app_context():
        user = User(username="test")
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()

    client.get("/login")

    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]

    response = client.post(
        "/login",
        data={
            "username": "test",
            "password": "password123",
            "csrf_token": csrf_token,
        },
    )

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert "_user_id" in session

    return client
