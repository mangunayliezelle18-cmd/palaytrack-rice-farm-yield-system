import pandas as pd
from collections import OrderedDict
from ..models import FarmRecord, Farm, Season


def build_season_summary(user=None):
    query = FarmRecord.query

    if user and user.role == "farm_owner":
        query = query.join(Farm).filter(Farm.farmer_id == user.farmer_id)

    rows = []
    for record in query.all():
        rows.append({
            "season_id": record.season_id,
            "season": f"{record.season.name} {record.season.year}",
            "farm_id": record.farm_id,
            "area": record.farm.area_hectares or 0,
            "harvest_kg": record.harvested_kg,
            "cost_php": record.total_cost,
        })

    if not rows:
        return []

    frame = pd.DataFrame(rows)
    production = frame.groupby(["season_id", "season"], as_index=False).agg(
        harvest_kg=("harvest_kg", "sum"), total_cost=("cost_php", "sum")
    )
    areas = frame[["season_id", "farm_id", "area"]].drop_duplicates(
        ["season_id", "farm_id"]
    ).groupby("season_id", as_index=False).agg(area=("area", "sum"))
    result = production.merge(areas, on="season_id")
    result["average_yield"] = result.apply(
        lambda row: row["harvest_kg"] / row["area"] if row["area"] else 0,
        axis=1,
    )
    return result[["season", "harvest_kg", "average_yield", "total_cost"]].round(2).to_dict(orient="records")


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
    empty = {
        "has_data": False, "total_area": 0, "total_production": 0,
        "total_production_tons": 0, "weighted_yield": 0, "total_cost": 0,
        "cost_per_hectare": 0, "cost_per_kilogram": 0,
        "season_summary": [], "farm_summary": [], "farmer_summary": [],
        "trend": [], "variety_summary": [], "season_variety_summary": [],
        "farm_variety_summary": [], "farmer_variety_summary": [],
        "trend_by_variety": [],
    }
    if not records:
        return empty

    distinct_farms = {}
    for record in records:
        distinct_farms.setdefault(record.farm_id, record.farm.area_hectares or 0)

    total_area = sum(distinct_farms.values())
    total_production = sum(record.harvested_kg or 0 for record in records)
    total_cost = sum(record.total_cost for record in records)

    seasons, farms, farmers = OrderedDict(), OrderedDict(), OrderedDict()
    varieties, season_varieties = OrderedDict(), OrderedDict()
    farm_varieties, farmer_varieties = OrderedDict(), OrderedDict()
    trends, variety_trends = OrderedDict(), OrderedDict()

    for record in records:
        variety = (record.rice_variety or "Unspecified variety").strip() or "Unspecified variety"
        season_key = f"{record.season.name} {record.season.year}"
        period = record.harvest_date.strftime("%Y-%m") if record.harvest_date else str(record.season.year)
        production_value = record.harvested_kg or 0
        cost_value = record.total_cost
        area_value = record.farm.area_hectares or 0
        farmer_name = record.farm.farmer.full_name

        season = seasons.setdefault(season_key, {"season": season_key, "production": 0, "cost": 0, "farm_ids": set()})
        season["production"] += production_value
        season["cost"] += cost_value
        season["farm_ids"].add(record.farm_id)

        farm = farms.setdefault(record.farm_id, {"farm": record.farm.name, "farmer": farmer_name, "area": area_value, "production": 0, "cost": 0})
        farm["production"] += production_value
        farm["cost"] += cost_value

        farmer = farmers.setdefault(farmer_name, {"farmer": farmer_name, "production": 0, "cost": 0, "farm_ids": set()})
        farmer["production"] += production_value
        farmer["cost"] += cost_value
        farmer["farm_ids"].add(record.farm_id)

        variety_item = varieties.setdefault(variety, {"variety": variety, "production": 0, "cost": 0, "farm_ids": set(), "records": 0})
        variety_item["production"] += production_value
        variety_item["cost"] += cost_value
        variety_item["farm_ids"].add(record.farm_id)
        variety_item["records"] += 1

        sv_key = (season_key, variety)
        sv = season_varieties.setdefault(sv_key, {"season": season_key, "variety": variety, "production": 0, "cost": 0, "farm_ids": set()})
        sv["production"] += production_value
        sv["cost"] += cost_value
        sv["farm_ids"].add(record.farm_id)

        fv_key = (record.farm_id, variety)
        fv = farm_varieties.setdefault(fv_key, {"farm": record.farm.name, "farmer": farmer_name, "variety": variety, "area": area_value, "production": 0, "cost": 0})
        fv["production"] += production_value
        fv["cost"] += cost_value

        frv_key = (farmer_name, variety)
        frv = farmer_varieties.setdefault(frv_key, {"farmer": farmer_name, "variety": variety, "production": 0, "cost": 0, "farm_ids": set()})
        frv["production"] += production_value
        frv["cost"] += cost_value
        frv["farm_ids"].add(record.farm_id)

        trends.setdefault(period, 0)
        trends[period] += production_value
        variety_trends.setdefault((period, variety), 0)
        variety_trends[(period, variety)] += production_value

    season_summary = []
    for item in seasons.values():
        area = sum(distinct_farms[farm_id] for farm_id in item["farm_ids"])
        season_summary.append({
            "season": item["season"], "production": round(item["production"], 2),
            "yield": round(item["production"] / area, 2) if area else 0,
            "cost": round(item["cost"], 2),
            "cost_per_hectare": round(item["cost"] / area, 2) if area else 0,
        })

    farm_summary = [{
        "farm": item["farm"], "farmer": item["farmer"], "area": round(item["area"], 2),
        "production": round(item["production"], 2),
        "yield": round(item["production"] / item["area"], 2) if item["area"] else 0,
        "cost": round(item["cost"], 2),
    } for item in farms.values()]

    farmer_summary = []
    for item in farmers.values():
        area = sum(distinct_farms[farm_id] for farm_id in item["farm_ids"])
        farmer_summary.append({
            "farmer": item["farmer"], "production": round(item["production"], 2),
            "area": round(area, 2), "yield": round(item["production"] / area, 2) if area else 0,
            "cost": round(item["cost"], 2),
        })

    variety_summary = []
    for item in varieties.values():
        area = sum(distinct_farms[farm_id] for farm_id in item["farm_ids"])
        variety_summary.append({
            "variety": item["variety"], "production": round(item["production"], 2),
            "area": round(area, 2), "yield": round(item["production"] / area, 2) if area else 0,
            "cost": round(item["cost"], 2), "records": item["records"],
        })

    season_variety_summary = []
    for item in season_varieties.values():
        area = sum(distinct_farms[farm_id] for farm_id in item["farm_ids"])
        season_variety_summary.append({
            "season": item["season"], "variety": item["variety"],
            "production": round(item["production"], 2),
            "yield": round(item["production"] / area, 2) if area else 0,
            "cost": round(item["cost"], 2),
            "cost_per_hectare": round(item["cost"] / area, 2) if area else 0,
        })

    farm_variety_summary = [{
        "farm": item["farm"], "farmer": item["farmer"], "variety": item["variety"],
        "area": round(item["area"], 2), "production": round(item["production"], 2),
        "yield": round(item["production"] / item["area"], 2) if item["area"] else 0,
        "cost": round(item["cost"], 2),
    } for item in farm_varieties.values()]

    farmer_variety_summary = []
    for item in farmer_varieties.values():
        area = sum(distinct_farms[farm_id] for farm_id in item["farm_ids"])
        farmer_variety_summary.append({
            "farmer": item["farmer"], "variety": item["variety"],
            "production": round(item["production"], 2), "area": round(area, 2),
            "yield": round(item["production"] / area, 2) if area else 0,
            "cost": round(item["cost"], 2),
        })

    trend = [{"period": period, "production": round(value, 2)} for period, value in sorted(trends.items())]
    trend_by_variety = [
        {"period": period, "variety": variety, "production": round(value, 2)}
        for (period, variety), value in sorted(variety_trends.items())
    ]

    return {
        "has_data": True,
        "total_area": round(total_area, 2),
        "total_production": round(total_production, 2),
        "total_production_tons": round(total_production / 1000, 2),
        "weighted_yield": round(total_production / total_area, 2) if total_area else 0,
        "total_cost": round(total_cost, 2),
        "cost_per_hectare": round(total_cost / total_area, 2) if total_area else 0,
        "cost_per_kilogram": round(total_cost / total_production, 4) if total_production else 0,
        "season_summary": season_summary,
        "farm_summary": sorted(farm_summary, key=lambda x: x["production"], reverse=True),
        "farmer_summary": sorted(farmer_summary, key=lambda x: x["production"], reverse=True),
        "trend": trend,
        "variety_summary": sorted(variety_summary, key=lambda x: x["production"], reverse=True),
        "season_variety_summary": sorted(season_variety_summary, key=lambda x: (x["season"], x["variety"])),
        "farm_variety_summary": sorted(farm_variety_summary, key=lambda x: (x["farm"], x["variety"])),
        "farmer_variety_summary": sorted(farmer_variety_summary, key=lambda x: (x["farmer"], x["variety"])),
        "trend_by_variety": trend_by_variety,
    }
