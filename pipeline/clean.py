def clean_rows(validation_data):
    valid_rows = validation_data.get("valid_rows", [])
    rejected_rows = list(validation_data.get("rejected_rows", []))

    cleaned_rows = []
    seen_rows = set()

    for item in valid_rows:
        if isinstance(item, dict) and "_pipeline_row_number" in item:
            row_number = item["_pipeline_row_number"]
            original_row = {
                key: value
                for key, value in item.items()
                if key != "_pipeline_row_number"
            }
        else:
            row_number = len(cleaned_rows) + len(rejected_rows) + 2
            original_row = item

        cleaned_row = {
            key: value.strip() if isinstance(value, str) else value
            for key, value in original_row.items()
        }

        signature = tuple(
            (key, str(value).strip().casefold())
            for key, value in sorted(cleaned_row.items())
        )

        if signature in seen_rows:
            rejected_rows.append({
                "row_number": row_number,
                "reasons": ["Duplicate row found in uploaded CSV"],
            })
            continue

        seen_rows.add(signature)
        cleaned_row["_pipeline_row_number"] = row_number
        cleaned_rows.append(cleaned_row)

    return {
        "cleaned_rows": cleaned_rows,
        "rejected_rows": rejected_rows,
        "records_in": len(valid_rows),
        "records_out": len(cleaned_rows),
        "rejected_count": len(rejected_rows),
    }
