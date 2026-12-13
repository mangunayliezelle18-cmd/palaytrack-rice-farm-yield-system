from math import isfinite


class ProcessingError(Exception):
    """Raised when a row cannot be processed."""


def process_rows(clean_data, farm_area_resolver):
    processed_rows = []
    rejected_rows = list(clean_data.get("rejected_rows", []))
    cleaned_rows = clean_data.get("cleaned_rows", [])

    for index, row in enumerate(cleaned_rows, start=2):
        row_number = row.get("_pipeline_row_number", index)

        try:
            area = float(farm_area_resolver(row))
            harvest = float(row["Harvest (kg)"])
            cost_text = (row.get("Input cost (PHP)") or "").strip()
            cost = float(cost_text) if cost_text else 0.0

            if not isfinite(area) or area <= 0:
                raise ProcessingError("Farm area must be greater than zero.")

            if not all(
                isfinite(value) and value >= 0
                for value in (harvest, cost)
            ):
                raise ProcessingError(
                    "Harvest and input cost must be non-negative."
                )

            processed_row = dict(row)
            processed_row["Yield (kg/ha)"] = round(harvest / area, 2)
            processed_row["Cost per hectare (PHP)"] = round(cost / area, 2)
            processed_row["_farm_area_hectares"] = area

            processed_rows.append(processed_row)

        except ProcessingError as exc:
            rejected_rows.append({
                "row_number": row_number,
                "reasons": [str(exc)],
            })
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            rejected_rows.append({
                "row_number": row_number,
                "reasons": ["Unable to process farm record."],
            })

    return {
        "processed_rows": processed_rows,
        "rejected_rows": rejected_rows,
        "records_in": len(cleaned_rows),
        "records_out": len(processed_rows),
        "rejected_count": len(rejected_rows),
    }
