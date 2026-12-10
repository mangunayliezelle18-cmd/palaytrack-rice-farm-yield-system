import pytest
from app import create_app
from app.extensions import db
class TestConfig:
    TESTING=True
    SECRET_KEY="test"
    SQLALCHEMY_DATABASE_URI="sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS=False
@pytest.fixture
def app():
    app=create_app(TestConfig)
    with app.app_context():
        db.drop_all(); db.create_all()
        yield app
        db.session.remove(); db.drop_all()
@pytest.fixture
def client(app): return app.test_client()
@pytest.fixture
def logged_client(app,client):
    from app.models import User
    with app.app_context():
        u=User(username="test"); u.set_password("password123"); db.session.add(u); db.session.commit()
    client.get("/login")
    with client.session_transaction() as session:
        csrf_token = session["_csrf_token"]
    client.post("/login",data={"username":"test","password":"password123","csrf_token":csrf_token})
    return client
