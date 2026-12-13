import sqlite3

DB_PATH = "instance/rice_farm.db"


def migrate():
    db = sqlite3.connect(DB_PATH)
    try:
        db.execute("BEGIN IMMEDIATE")
        columns = {row[1] for row in db.execute("PRAGMA table_info(user)")}

        if "display_name" not in columns:
            db.execute(
                "ALTER TABLE user ADD COLUMN display_name VARCHAR(120)"
            )
            print("Added user.display_name.")
        else:
            print("user.display_name already exists.")

        db.execute("UPDATE user SET display_name = NULL WHERE display_name = ''")
        db.commit()
        print("SQLite integrity:", db.execute("PRAGMA integrity_check").fetchone()[0])
        print("Foreign-key violations:", len(db.execute("PRAGMA foreign_key_check").fetchall()))
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    migrate()
