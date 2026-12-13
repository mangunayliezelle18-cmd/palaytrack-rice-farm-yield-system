from datetime import datetime

from sqlalchemy import func

from app.extensions import db
from app.models import Farmer, Farm, Season, FarmRecord, InputCost


class StorageError(Exception):
    """Raised when pipeline records cannot be stored safely."""


def store_rows(processed_data):
    processed_rows = processed_data.get("processed_rows", [])
    rejected_rows = list(processed_data.get("rejected_rows", []))

    # Preserve the existing all-or-nothing import behavior.
    if rejected_rows:
        return {
            "stored_count": 0,
            "records_in": len(processed_rows),
            "records_out": 0,
            "rejected_rows": rejected_rows,
            "status": "cancelled",
            "message": "Import cancelled. No records were saved.",
        }

    if not processed_rows:
        return {
            "stored_count": 0,
            "records_in": 0,
            "records_out": 0,
            "rejected_rows": [],
            "status": "cancelled",
            "message": "No valid records to store.",
        }

    prepared = []
    errors = []
    seen = set()

    try:
        for row_number, row in enumerate(processed_rows, start=2):
            try:
                farmer_name = (row.get("Farmer") or "").strip()
                farm_name = (row.get("Farm") or "").strip()
                season_name = (row.get("Season") or "").strip()
                variety = (row.get("Rice variety") or "").strip()
                year = int(row["Year"])
                harvest_kg = float(row["Harvest (kg)"])
                cost_text = (row.get("Input cost (PHP)") or "").strip()
                total_cost = float(cost_text) if cost_text else 0.0

                planting_text = (row.get("Planting date") or "").strip()
                harvest_text = (row.get("Harvest date") or "").strip()

                planting_date = (
                    datetime.strptime(planting_text, "%Y-%m-%d").date()
                    if planting_text else None
                )
                harvest_date = (
                    datetime.strptime(harvest_text, "%Y-%m-%d").date()
                    if harvest_text else None
                )

                farmers = Farmer.query.filter(
                    func.lower(Farmer.full_name) == farmer_name.lower()
                ).all()

                if len(farmers) != 1:
                    raise ValueError("Farmer is missing or ambiguous.")

                farms = Farm.query.filter(
                    Farm.farmer_id == farmers[0].id,
                    func.lower(Farm.name) == farm_name.lower()
                ).all()

                if len(farms) != 1:
                    raise ValueError("Farm is missing or ambiguous for this farmer.")

                seasons = Season.query.filter(
                    func.lower(Season.name) == season_name.lower(),
                    Season.year == year
                ).all()

                if len(seasons) != 1:
                    raise ValueError("Season and year are missing or ambiguous.")

                farm = farms[0]
                season = seasons[0]

                if not farm.area_hectares or farm.area_hectares <= 0:
                    raise ValueError("Farm area must be greater than zero.")

                duplicate_key = (
                    farm.id,
                    season.id,
                    variety.lower(),
                    planting_date,
                    harvest_date,
                    harvest_kg,
                )

                existing = FarmRecord.query.filter_by(
                    farm_id=farm.id,
                    season_id=season.id,
                    rice_variety=variety,
                    planting_date=planting_date,
                    harvest_date=harvest_date,
                    harvested_kg=harvest_kg,
                ).first()

                if existing or duplicate_key in seen:
                    raise ValueError("Duplicate harvest record.")

                seen.add(duplicate_key)
                prepared.append({
                    "farm_id": farm.id,
                    "season_id": season.id,
                    "variety": variety,
                    "planting_date": planting_date,
                    "harvest_date": harvest_date,
                    "harvest_kg": harvest_kg,
                    "total_cost": total_cost,
                })

            except (ValueError, KeyError, TypeError) as exc:
                errors.append({
                    "row_number": row_number,
                    "reasons": [str(exc)],
                })

        if errors:
            return {
                "stored_count": 0,
                "records_in": len(processed_rows),
                "records_out": 0,
                "rejected_rows": errors,
                "status": "cancelled",
                "message": "Import cancelled. No records were saved.",
            }

        for item in prepared:
            record = FarmRecord(
                farm_id=item["farm_id"],
                season_id=item["season_id"],
                rice_variety=item["variety"],
                planting_date=item["planting_date"],
                harvest_date=item["harvest_date"],
                harvested_kg=item["harvest_kg"],
            )
            db.session.add(record)
            db.session.flush()

            if item["total_cost"] > 0:
                db.session.add(InputCost(
                    record_id=record.id,
                    category="Imported total",
                    description="Total imported from CSV export",
                    amount=item["total_cost"],
                ))

        db.session.commit()

        return {
            "stored_count": len(prepared),
            "records_in": len(processed_rows),
            "records_out": len(prepared),
            "rejected_rows": [],
            "status": "success",
            "message": f"Successfully stored {len(prepared)} record(s).",
        }

    except Exception as exc:
        db.session.rollback()
        raise StorageError(
            "Storage failed. No records were saved."
        ) from exc
