import os
import secrets
import click
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, jsonify, redirect, request, url_for
from .config import Config
from .extensions import db, login_manager

def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)
    app.config.setdefault("ENVIRONMENT", "development")
    environment = str(app.config["ENVIRONMENT"]).lower()
    secret_key = app.config.get("SECRET_KEY")
    if environment == "production" and (
        not secret_key
        or len(secret_key) < 32
        or secret_key.lower().startswith(("replace-with-", "generate-with-"))
    ):
        raise RuntimeError(
            "Production requires a SECRET_KEY with at least 32 characters."
        )
    if not secret_key:
        app.config["SECRET_KEY"] = secrets.token_urlsafe(32)
    app.config["DEBUG"] = (
        bool(app.config.get("DEBUG", False))
        and environment == "development"
    )
    app.config["SESSION_COOKIE_SECURE"] = environment == "production"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_GENERATION"] = secrets.token_urlsafe(32)
    app.config.setdefault("PERMANENT_SESSION_LIFETIME", 3600)
    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/"):
            return jsonify({
                "error": "Authentication required."
            }), 401

        return redirect(
            url_for("auth.login", next=request.url)
        )

    from . import models
    from .routes import register_blueprints
    register_blueprints(app)

    @app.cli.command("create-admin")
    def create_admin():
        username = click.prompt("Administrator username").strip()
        if not username or len(username) > 80:
            raise click.ClickException("Enter a username of 1 to 80 characters.")
        if db.session.query(models.User).filter(
            db.func.lower(models.User.username) == username.lower()
        ).first():
            raise click.ClickException("That username already exists.")

        password = click.prompt(
            "Administrator password",
            hide_input=True,
            confirmation_prompt=True,
        )
        if len(password) < 8:
            raise click.ClickException(
                "The administrator password must be at least 8 characters."
            )

        user = models.User(
            username=username,
            role="administrator",
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo("Administrator account created.")

    with app.app_context():
        db.create_all()
    return app
