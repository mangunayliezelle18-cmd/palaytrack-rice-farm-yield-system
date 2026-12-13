import sqlite3

db = sqlite3.connect("instance/rice_farm.db")
db.row_factory = sqlite3.Row

print("\n=== EXISTING RECORD COUNTS ===")

for table in ["user", "farmer", "farm", "season", "farm_record", "input_cost"]:
    count = db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    print(f"{table}: {count}")

print("\n=== ADMIN ACCOUNT CHECK ===")

for row in db.execute("SELECT id, username, length(password_hash) AS password_length FROM user"):
    print(dict(row))

print("\n=== USER TABLE SCHEMA ===")

for row in db.execute("PRAGMA table_info(user)"):
    print(dict(row))

print("\n=== DATABASE INTEGRITY ===")
print(db.execute("PRAGMA integrity_check").fetchone()[0])

db.close()
