import os

BASE_DIR = os.path.abspath(
    os.path.dirname(os.path.dirname(__file__))
)

database_url = os.getenv("DATABASE_URL")

if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql+psycopg://", 1
        )
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://", "postgresql+psycopg://", 1
        )


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    DEBUG = ENVIRONMENT.lower() == "development"

    SQLALCHEMY_DATABASE_URI = (
        database_url
        or "sqlite:///" + os.path.join(
            BASE_DIR, "instance", "rice_farm.db"
        )
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False