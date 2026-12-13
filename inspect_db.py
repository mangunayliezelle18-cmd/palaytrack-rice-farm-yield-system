from app import create_app
from app.extensions import db
from app.models import User
from sqlalchemy import inspect

app = create_app()

with app.app_context():
    inspector = inspect(db.engine)

    print("\n=== DATABASE TABLES ===")
    for table in inspector.get_table_names():
        print(table)

    print("\n=== EXISTING USERS ===")
    for user in User.query.all():
        print(f"ID: {user.id} | Username: {user.username}")

    print("\n=== USER TABLE COLUMNS ===")
    for column in inspector.get_columns("user"):
        print(column["name"], column["type"])
