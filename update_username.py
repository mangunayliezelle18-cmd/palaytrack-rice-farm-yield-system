import sqlite3

DB_PATH = "instance/rice_farm.db"
OLD_USERNAME = "liezelle.mangunay"
NEW_USERNAME = "liezellemangunay@gmail.com"

db = sqlite3.connect(DB_PATH)

try:
    db.execute("BEGIN IMMEDIATE")

    user = db.execute(
        "SELECT id, username FROM user WHERE id = 1"
    ).fetchone()

    if not user:
        raise Exception("Hindi makita ang existing user ID 1.")

    if user[1] != OLD_USERNAME:
        raise Exception(f"Unexpected username: {user[1]}")

    db.execute(
        "UPDATE user SET username = ? WHERE id = 1",
        (NEW_USERNAME,)
    )

    db.commit()

    print("SUCCESS: Username updated.")
    print("Account:", db.execute(
        "SELECT id, username FROM user WHERE id = 1"
    ).fetchone())

except Exception:
    db.rollback()
    raise

finally:
    db.close()
