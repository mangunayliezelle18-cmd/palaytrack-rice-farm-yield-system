import pandas as pd
from collections import OrderedDict
from datetime import datetime
from ..models import FarmRecord, Farm, Season


def build_season_summary(user=None):
    query = FarmRecord.query

    if user and user.role == "farm_owner":
        query = query.join(Farm).filter(Farm.farmer_id == user.farmer_id)

    rows = []

    for r in query.all():
        rows.append({
            "season_id": r.season_id,
            "season": f"{r.season.name} {r.season.year}",
            "farm_id": r.farm_id,
            "area": r.farm.area_hectares or 0,
            "harvest_kg": r.harvested_kg,
            "cost_php": r.total_cost
        })

    if not rows:
        return []

    frame = pd.DataFrame(rows)

    production = frame.groupby(
        ["season_id", "season"],
        as_index=False,
    ).agg(
        harvest_kg=("harvest_kg", "sum"),
        total_cost=("cost_php", "sum")
    )
    areas = frame[["season_id", "farm_id", "area"]].drop_duplicates(
        ["season_id", "farm_id"]
    ).groupby("season_id", as_index=False).agg(
        area=("area", "sum")
    )
    result = production.merge(areas, on="season_id")
    result["average_yield"] = result.apply(
        lambda row: row["harvest_kg"] / row["area"] if row["area"] else 0,
        axis=1,
    )
    return result[
        ["season", "harvest_kg", "average_yield", "total_cost"]
    ].round(2).to_dict(orient="records")


def build_analytics(user=None, farm_id=None, season_id=None, crop_year=None,
                    start_date=None, end_date=None):
    query = FarmRecord.query.join(Farm).join(Season)

    if user and user.role == "farm_owner":
        query = query.filter(Farm.farmer_id == user.farmer_id)
    if farm_id:
        query = query.filter(FarmRecord.farm_id == int(farm_id))
    if season_id:
        query = query.filter(FarmRecord.season_id == int(season_id))
    if crop_year:
        query = query.filter(Season.year == int(crop_year))
    if start_date:
        query = query.filter(FarmRecord.harvest_date >= start_date)
    if end_date:
        query = query.filter(FarmRecord.harvest_date <= end_date)

    records = query.all()
    if not records:
        return {
            "has_data": False,
            "total_area": 0,
            "total_production": 0,
            "total_production_tons": 0,
            "weighted_yield": 0,
            "total_cost": 0,
            "cost_per_hectare": 0,
            "cost_per_kilogram": 0,
            "season_summary": [],
            "farm_summary": [],
            "farmer_summary": [],
            "trend": [],
        }

    distinct_farms = {}
    for record in records:
        distinct_farms.setdefault(record.farm_id, record.farm.area_hectares or 0)

    total_area = sum(distinct_farms.values())
    total_production = sum(record.harvested_kg or 0 for record in records)
    total_cost = sum(record.total_cost for record in records)

    seasons = OrderedDict()
    farms = OrderedDict()
    farmers = OrderedDict()
    trends = OrderedDict()

    for record in records:
        season_key = f"{record.season.name} {record.season.year}"
        season = seasons.setdefault(season_key, {
            "season": season_key,
            "production": 0,
            "cost": 0,
            "farm_ids": set(),
        })
        season["production"] += record.harvested_kg or 0
        season["cost"] += record.total_cost
        season["farm_ids"].add(record.farm_id)

        farm = farms.setdefault(record.farm_id, {
            "farm": record.farm.name,
            "farmer": record.farm.farmer.full_name,
            "area": record.farm.area_hectares or 0,
            "production": 0,
            "cost": 0,
        })
        farm["production"] += record.harvested_kg or 0
        farm["cost"] += record.total_cost

        farmer_name = record.farm.farmer.full_name
        farmer = farmers.setdefault(farmer_name, {
            "farmer": farmer_name,
            "production": 0,
            "cost": 0,
            "farm_ids": set(),
        })
        farmer["production"] += record.harvested_kg or 0
        farmer["cost"] += record.total_cost
        farmer["farm_ids"].add(record.farm_id)

        period = (
            record.harvest_date.strftime("%Y-%m")
            if record.harvest_date
            else f"{record.season.year}"
        )
        trends.setdefault(period, 0)
        trends[period] += record.harvested_kg or 0

    season_summary = []
    for season in seasons.values():
        area = sum(distinct_farms[farm_id] for farm_id in season["farm_ids"])
        season_summary.append({
            "season": season["season"],
            "production": round(season["production"], 2),
            "yield": round(season["production"] / area, 2) if area else 0,
            "cost": round(season["cost"], 2),
            "cost_per_hectare": round(season["cost"] / area, 2) if area else 0,
        })

    farm_summary = []
    for farm in farms.values():
        farm_summary.append({
            "farm": farm["farm"],
            "farmer": farm["farmer"],
            "area": round(farm["area"], 2),
            "production": round(farm["production"], 2),
            "yield": round(farm["production"] / farm["area"], 2)
                     if farm["area"] else 0,
            "cost": round(farm["cost"], 2),
        })

    farmer_summary = []
    for farmer in farmers.values():
        area = sum(distinct_farms[farm_id] for farm_id in farmer["farm_ids"])
        farmer_summary.append({
            "farmer": farmer["farmer"],
            "production": round(farmer["production"], 2),
            "area": round(area, 2),
            "yield": round(farmer["production"] / area, 2) if area else 0,
            "cost": round(farmer["cost"], 2),
        })

    trend = [
        {"period": period, "production": round(production, 2)}
        for period, production in sorted(trends.items())
    ]

    return {
        "has_data": True,
        "total_area": round(total_area, 2),
        "total_production": round(total_production, 2),
        "total_production_tons": round(total_production / 1000, 2),
        "weighted_yield": round(total_production / total_area, 2)
                          if total_area else 0,
        "total_cost": round(total_cost, 2),
        "cost_per_hectare": round(total_cost / total_area, 2)
                            if total_area else 0,
        "cost_per_kilogram": round(total_cost / total_production, 4)
                             if total_production else 0,
        "season_summary": season_summary,
        "farm_summary": sorted(farm_summary, key=lambda x: x["production"], reverse=True),
        "farmer_summary": sorted(farmer_summary, key=lambda x: x["production"], reverse=True),
        "trend": trend,
    }
