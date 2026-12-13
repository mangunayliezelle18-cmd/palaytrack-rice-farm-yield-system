from datetime import datetime
from math import isfinite


REQUIRED_HEADERS = [
    "Farmer",
    "Farm",
    "Location",
    "Area (ha)",
    "Season",
    "Year",
    "Rice variety",
    "Planting date",
    "Harvest date",
    "Harvest (kg)",
    "Input cost (PHP)",
]


class ValidationError(Exception):
    """Raised when CSV structure is invalid."""


def validate_csv(acquired_data):
    headers = acquired_data.get("headers", [])

    missing_headers = [
        header for header in REQUIRED_HEADERS
        if header not in headers
    ]

    if missing_headers:
        raise ValidationError(
            "Missing required columns: " + ", ".join(missing_headers)
        )

    valid_rows = []
    rejected_rows = []
    source_rows = acquired_data.get("rows", [])

    for row_number, row in enumerate(source_rows, start=2):
        errors = []

        for field in ("Farmer", "Farm", "Season", "Rice variety"):
            if not (row.get(field) or "").strip():
                errors.append(f"{field} is required")

        for field in ("Area (ha)", "Harvest (kg)"):
            try:
                value = float(row.get(field, ""))
                if not isfinite(value) or value < 0:
                    errors.append(f"{field} must be a non-negative number")
            except (TypeError, ValueError):
                errors.append(f"{field} must be a valid number")

        cost_text = (row.get("Input cost (PHP)") or "").strip()
        if cost_text:
            try:
                cost = float(cost_text)
                if not isfinite(cost) or cost < 0:
                    errors.append("Input cost (PHP) must be non-negative")
            except (TypeError, ValueError):
                errors.append("Input cost (PHP) must be a valid number")

        try:
            int(row.get("Year", ""))
        except (TypeError, ValueError):
            errors.append("Year must be a valid integer")

        for field in ("Planting date", "Harvest date"):
            date_text = (row.get(field) or "").strip()
            if date_text:
                try:
                    datetime.strptime(date_text, "%Y-%m-%d")
                except ValueError:
                    errors.append(f"{field} must use YYYY-MM-DD format")

        if errors:
            rejected_rows.append({
                "row_number": row_number,
                "reasons": errors,
            })
        else:
            valid_row = dict(row)
            valid_row["_pipeline_row_number"] = row_number
            valid_rows.append(valid_row)

    return {
        "valid_rows": valid_rows,
        "rejected_rows": rejected_rows,
        "records_in": len(source_rows),
        "records_out": len(valid_rows),
        "rejected_count": len(rejected_rows),
    }
