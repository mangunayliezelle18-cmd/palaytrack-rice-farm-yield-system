import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
BACKUP_ROOT = PROJECT_ROOT.parent / "rice-farm-yield-system-backups"


def create_backup():
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = BACKUP_ROOT / f"pre_changes_{stamp}"
    if destination.exists():
        destination = BACKUP_ROOT / f"pre_changes_{stamp}_duplicate"

    destination.mkdir(parents=True, exist_ok=False)
    shutil.copytree(PROJECT_ROOT / "app", destination / "app")
    shutil.copytree(PROJECT_ROOT / "tests", destination / "tests")

    for name in (
        "requirements.txt",
        "README.md",
        "Procfile",
        "run.py",
        ".env.example",
        ".gitignore",
        "create_backup.py",
    ):
        source = PROJECT_ROOT / name
        if source.exists():
            shutil.copy2(source, destination / name)

    source_database = PROJECT_ROOT / "instance" / "rice_farm.db"
    destination_database = destination / "rice_farm.db"
    source = sqlite3.connect(source_database)
    target = sqlite3.connect(destination_database)
    source.backup(target)
    target.close()
    source.close()

    target_db = sqlite3.connect(destination_database)
    tables = (
        "user", "farmer", "farm", "season", "farm_record",
        "input_cost", "notification", "user_preference", "system_setting",
    )
    verification = {
        "timestamp": stamp,
        "integrity": target_db.execute("PRAGMA integrity_check").fetchone()[0],
        "foreign_key_violations": len(
            target_db.execute("PRAGMA foreign_key_check").fetchall()
        ),
        "record_counts": {
            table: target_db.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
            for table in tables
        },
    }
    target_db.close()
    (destination / "verification.json").write_text(
        json.dumps(verification, indent=2),
        encoding="utf-8",
    )
    print(destination)
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    create_backup()
