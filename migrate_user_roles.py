import sqlite3

DB_PATH = "instance/rice_farm.db"

db = sqlite3.connect(DB_PATH)

try:
    db.execute("BEGIN IMMEDIATE")

    columns = {
        row[1] for row in db.execute("PRAGMA table_info(user)")
    }

    if "role" not in columns:
        db.execute(
            "ALTER TABLE user ADD COLUMN role TEXT NOT NULL DEFAULT 'viewer'"
        )
        print("Added role column.")

    if "is_active" not in columns:
        db.execute(
            "ALTER TABLE user ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1"
        )
        print("Added is_active column.")

    if "farmer_id" not in columns:
        db.execute(
            "ALTER TABLE user ADD COLUMN farmer_id INTEGER REFERENCES farmer(id)"
        )
        print("Added farmer_id column.")

    db.execute("""
        UPDATE user
        SET username = 'liezellemangunay@gmail.com',
            role = 'administrator',
            is_active = 1
        WHERE id = 1
    """)

    db.commit()

    print("\n=== UPDATED ADMIN ACCOUNT ===")
    print(dict(zip(
        ["id", "username", "role", "is_active", "farmer_id"],
        db.execute("""
            SELECT id, username, role, is_active, farmer_id
            FROM user WHERE id = 1
        """).fetchone()
    )))

    print("\n=== DATABASE INTEGRITY ===")
    print(db.execute("PRAGMA integrity_check").fetchone()[0])

except Exception:
    db.rollback()
    raise

finally:
    db.close()
