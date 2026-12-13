
from datetime import date

from app import create_app
from app.extensions import db
from app.models import Farmer, Farm, Season, FarmRecord, InputCost

app = create_app()

with app.app_context():
    db.create_all()

    # 1. Farmers - fictional demo data
    farmer_data = [
        ("Juan Dela Cruz", "09170000001"),
        ("Maria Santos", "09170000002"),
        ("Pedro Reyes", "09170000003"),
        ("Ana Bautista", "09170000004"),
        ("Jose Garcia", "09170000005"),
    ]

    farmers = {}

    for name, phone in farmer_data:
        farmer = Farmer.query.filter_by(full_name=name).first()

        if not farmer:
            farmer = Farmer(
                full_name=name,
                phone=phone,
                address="Bugallon, Pangasinan"
            )
            db.session.add(farmer)
            db.session.flush()

        farmers[name] = farmer

    # 2. Rice farms
    farm_data = [
        ("Dela Cruz Rice Farm", "Juan Dela Cruz", 2.5),
        ("Santos Rice Farm", "Maria Santos", 1.8),
        ("Reyes Rice Farm", "Pedro Reyes", 3.0),
        ("Bautista Rice Farm", "Ana Bautista", 2.0),
        ("Garcia Rice Farm", "Jose Garcia", 1.5),
    ]

    farms = {}

    for farm_name, farmer_name, area in farm_data:
        farm = Farm.query.filter_by(
            name=farm_name,
            farmer_id=farmers[farmer_name].id
        ).first()

        if not farm:
            farm = Farm(
                name=farm_name,
                location="Bugallon, Pangasinan",
                area_hectares=area,
                farmer_id=farmers[farmer_name].id
            )
            db.session.add(farm)
            db.session.flush()

        farms[farmer_name] = farm

    # 3. Cropping seasons
    season_data = [
        ("2025 Wet Season", 2025, "Wet Season"),
        ("2026 Dry Season", 2026, "Dry Season"),
        ("2026 Wet Season", 2026, "Wet Season"),
    ]

    seasons = {}

    for name, year, season_type in season_data:
        season = Season.query.filter_by(
            name=name, year=year
        ).first()

        if not season:
            season = Season(
                name=name,
                year=year,
                season_type=season_type
            )
            db.session.add(season)
            db.session.flush()

        seasons[name] = season

    # 4. Harvest records
    record_data = [
        ("Juan Dela Cruz", "2025 Wet Season", "NSIC Rc 222", date(2025, 6, 15), date(2025, 10, 20), 10500),
        ("Maria Santos", "2025 Wet Season", "NSIC Rc 216", date(2025, 6, 20), date(2025, 10, 25), 7800),
        ("Pedro Reyes", "2025 Wet Season", "NSIC Rc 222", date(2025, 6, 10), date(2025, 10, 18), 13500),
        ("Ana Bautista", "2025 Wet Season", "NSIC Rc 160", date(2025, 6, 18), date(2025, 10, 22), 8900),
        ("Jose Garcia", "2025 Wet Season", "NSIC Rc 216", date(2025, 6, 22), date(2025, 10, 28), 6900),

        ("Juan Dela Cruz", "2026 Dry Season", "NSIC Rc 222", date(2026, 1, 5), date(2026, 4, 25), 11500),
        ("Maria Santos", "2026 Dry Season", "NSIC Rc 216", date(2026, 1, 10), date(2026, 4, 28), 8200),
        ("Pedro Reyes", "2026 Wet Season", "NSIC Rc 222", date(2026, 6, 15), date(2026, 10, 20), 14000),
        ("Ana Bautista", "2026 Wet Season", "NSIC Rc 160", date(2026, 6, 18), date(2026, 10, 23), 9200),
        ("Jose Garcia", "2026 Wet Season", "NSIC Rc 216", date(2026, 6, 20), date(2026, 10, 26), 7100),
    ]

    categories = ["Seeds", "Fertilizer", "Labor"]

    for farmer_name, season_name, variety, planted, harvested, kg in record_data:
        farm = farms[farmer_name]
        season = seasons[season_name]

        record = FarmRecord.query.filter_by(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety=variety,
            planting_date=planted
        ).first()

        if record:
            continue

        record = FarmRecord(
            farm_id=farm.id,
            season_id=season.id,
            rice_variety=variety,
            planting_date=planted,
            harvest_date=harvested,
            harvested_kg=kg,
            notes="Fictional demonstration record - Bugallon"
        )

        db.session.add(record)
        db.session.flush()

        for category, amount in zip(categories, [4500, 8500, 6000]):
            db.session.add(InputCost(
                record_id=record.id,
                category=category,
                description=f"Demo {category.lower()} expense",
                amount=amount
            ))

    db.session.commit()

    print("Demo seeding completed!")
    print("Farmers:", Farmer.query.count())
    print("Farms:", Farm.query.count())
    print("Seasons:", Season.query.count())
    print("Harvest records:", FarmRecord.query.count())
    print("Input costs:", InputCost.query.count())
