
import getpass
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

SOURCE_DB = Path(__file__).parent / "instance" / "rice_farm.db"

TABLES = [
    "farmer",
    "season",
    "user",
    "farm",
    "farm_record",
    "input_cost",
    "notification",
    "user_preference",
    "system_setting",
]

BOOLEAN_COLUMNS = {
    "user": {"is_active"},
    "notification": {"is_read"},
    "user_preference": {"compact_sidebar", "notifications_enabled"},
}

DATE_COLUMNS = {
    "farm_record": {"planting_date", "harvest_date"},
}

DATETIME_COLUMNS = {
    "notification": {"created_at"},
}

FK_CHECKS = {
    "user.farmer_id": """
        SELECT COUNT(*) FROM "user" u
        LEFT JOIN farmer f ON f.id = u.farmer_id
        WHERE u.farmer_id IS NOT NULL AND f.id IS NULL
    """,
    "farm.farmer_id": """
        SELECT COUNT(*) FROM farm x
        LEFT JOIN farmer f ON f.id = x.farmer_id
        WHERE f.id IS NULL
    """,
    "farm_record.farm_id": """
        SELECT COUNT(*) FROM farm_record r
        LEFT JOIN farm f ON f.id = r.farm_id
        WHERE f.id IS NULL
    """,
    "farm_record.season_id": """
        SELECT COUNT(*) FROM farm_record r
        LEFT JOIN season s ON s.id = r.season_id
        WHERE s.id IS NULL
    """,
    "input_cost.record_id": """
        SELECT COUNT(*) FROM input_cost c
        LEFT JOIN farm_record r ON r.id = c.record_id
        WHERE r.id IS NULL
    """,
    "notification.target_user_id": """
        SELECT COUNT(*) FROM notification n
        LEFT JOIN "user" u ON u.id = n.target_user_id
        WHERE n.target_user_id IS NOT NULL AND u.id IS NULL
    """,
    "notification.farm_id": """
        SELECT COUNT(*) FROM notification n
        LEFT JOIN farm f ON f.id = n.farm_id
        WHERE n.farm_id IS NOT NULL AND f.id IS NULL
    """,
    "user_preference.user_id": """
        SELECT COUNT(*) FROM user_preference p
        LEFT JOIN "user" u ON u.id = p.user_id
        WHERE u.id IS NULL
    """,
}


def convert_value(table, column, value):
    if value is None:
        return None

    if column in BOOLEAN_COLUMNS.get(table, set()):
        return bool(value)

    if column in DATE_COLUMNS.get(table, set()):
        return date.fromisoformat(value) if isinstance(value, str) else value

    if column in DATETIME_COLUMNS.get(table, set()):
        return datetime.fromisoformat(value) if isinstance(value, str) else value

    return value


def main():
    if not SOURCE_DB.is_file():
        raise RuntimeError("SQLite source database was not found.")

    print("PalayTrack migration")
    print("SQLite source: READ-ONLY")

    database_url = getpass.getpass(
        "Paste the NEW Render EXTERNAL Database URL (hidden): "
    ).strip()

    if not database_url:
        raise RuntimeError("Database URL is required.")

    parsed = make_url(database_url)

    if parsed.get_backend_name() != "postgresql":
        raise RuntimeError("Destination must be PostgreSQL.")

    if parsed.drivername == "postgresql":
        database_url = parsed.set(
            drivername="postgresql+psycopg"
        ).render_as_string(hide_password=False)

    engine = create_engine(database_url, pool_pre_ping=True)

    try:
        # Read SQLite in read-only mode and close it reliably.
        source_uri = SOURCE_DB.resolve().as_uri() + "?mode=ro"

        with closing(sqlite3.connect(source_uri, uri=True)) as source:
            source.row_factory = sqlite3.Row

            integrity = source.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            if integrity != "ok":
                raise RuntimeError("SQLite integrity check failed.")

            if source.execute(
                "PRAGMA foreign_key_check"
            ).fetchall():
                raise RuntimeError(
                    "SQLite contains foreign-key violations."
                )

            source_tables = {
                row[0]
                for row in source.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }

            missing = set(TABLES) - source_tables
            if missing:
                raise RuntimeError(
                    f"Missing SQLite tables: {sorted(missing)}"
                )

            data = {}
            source_columns = {}

            for table in TABLES:
                source_columns[table] = {
                    row[1]
                    for row in source.execute(
                        f'PRAGMA table_info("{table}")'
                    )
                }

                data[table] = [
                    dict(row)
                    for row in source.execute(
                        f'SELECT * FROM "{table}"'
                    ).fetchall()
                ]

        # Load model metadata without creating a Flask app.
        from app.extensions import db
        from app import models  # noqa: F401

        metadata = db.metadata

        # PostgreSQL DDL and data inserts run in one transaction.
        # PostgreSQL supports transactional table creation.
        with engine.begin() as connection:
            inspector = inspect(connection)
            existing_tables = set(inspector.get_table_names())

            conflicts = existing_tables.intersection(TABLES)
            if conflicts:
                raise RuntimeError(
                    "Destination already contains PalayTrack tables. "
                    "Migration stopped without changing them."
                )

            # Check source schema against SQLAlchemy models.
            for table in TABLES:
                model_columns = {
                    column.name
                    for column in metadata.tables[table].columns
                }

                if source_columns[table] != model_columns:
                    raise RuntimeError(
                        f"Schema mismatch in {table}. Migration stopped."
                    )

            metadata.create_all(connection)

            inspector = inspect(connection)

            for table in TABLES:
                target_columns = {
                    column["name"]
                    for column in inspector.get_columns(table)
                }

                if target_columns != source_columns[table]:
                    raise RuntimeError(
                        f"PostgreSQL column mismatch in {table}."
                    )

            # Refuse to insert if any destination table has records.
            for table in TABLES:
                count = connection.execute(
                    text(f'SELECT COUNT(*) FROM "{table}"')
                ).scalar_one()

                if count != 0:
                    raise RuntimeError(
                        f"Destination table {table} is not empty."
                    )

            # Insert in foreign-key dependency order.
            for table in TABLES:
                rows = data[table]
                if not rows:
                    continue

                columns = list(rows[0].keys())
                column_sql = ", ".join(
                    f'"{column}"' for column in columns
                )
                value_sql = ", ".join(
                    f":{column}" for column in columns
                )

                statement = text(
                    f'INSERT INTO "{table}" '
                    f"({column_sql}) VALUES ({value_sql})"
                )

                converted_rows = [
                    {
                        column: convert_value(
                            table, column, row[column]
                        )
                        for column in columns
                    }
                    for row in rows
                ]

                connection.execute(statement, converted_rows)

            # Reset generated ID sequences after preserving original IDs.
            for table in TABLES:
                connection.execute(
                    text(
                        f"SELECT setval("
                        f"pg_get_serial_sequence('{table}', 'id'), "
                        f"COALESCE(MAX(id), 1), "
                        f"MAX(id) IS NOT NULL"
                        f") FROM \"{table}\""
                    )
                )

            # Verify every table's record count.
            for table in TABLES:
                actual = connection.execute(
                    text(f'SELECT COUNT(*) FROM "{table}"')
                ).scalar_one()

                expected = len(data[table])

                if actual != expected:
                    raise RuntimeError(
                        f"Count mismatch in {table}: "
                        f"expected {expected}, got {actual}."
                    )

            # Verify all expected foreign-key constraints exist.
            actual_fks = {
                (fk["constrained_columns"][0], fk["referred_table"])
                for table in TABLES
                for fk in inspect(connection).get_foreign_keys(table)
            }

            expected_fks = {
                ("farmer_id", "farmer"),
                ("farmer_id", "farmer"),
                ("farm_id", "farm"),
                ("season_id", "season"),
                ("record_id", "farm_record"),
                ("target_user_id", "user"),
                ("farm_id", "farm"),
                ("user_id", "user"),
            }

            if not expected_fks.issubset(actual_fks):
                raise RuntimeError(
                    "One or more expected foreign-key constraints are missing."
                )

            # Check for orphan records in every relationship.
            for relationship, query in FK_CHECKS.items():
                invalid = connection.execute(text(query)).scalar_one()

                if invalid:
                    raise RuntimeError(
                        f"Foreign-key verification failed: {relationship}; "
                        f"{invalid} orphan record(s)."
                    )

        print("\nMigration committed successfully.")
        print("Verified record counts:")

        for table in TABLES:
            print(f"{table}: {len(data[table])}")

        print("\nForeign-key relationships verified.")
        print("Original SQLite database was not modified.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
