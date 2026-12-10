import os
BASE_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    DEBUG = ENVIRONMENT.lower() == "development"
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or "sqlite:///" + os.path.join(BASE_DIR, "instance", "rice_farm.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
