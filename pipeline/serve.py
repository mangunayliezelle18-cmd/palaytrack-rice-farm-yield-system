def build_pipeline_summary(stage_results):
    summary = []

    for stage_name, result in stage_results.items():
        summary.append({
            "stage": stage_name,
            "status": result.get("status", "completed"),
            "records_in": result.get("records_in", 0),
            "records_out": result.get("records_out", 0),
            "rejected_count": result.get("rejected_count", 0),
            "duration_seconds": result.get("duration_seconds", 0),
        })

    return {
        "stages": summary,
        "total_stages": len(summary),
        "overall_status": (
            "completed"
            if all(stage["status"] == "completed" for stage in summary)
            else "failed"
        ),
    }
