from time import perf_counter

from pipeline.acquire import acquire_csv
from pipeline.validate import validate_csv
from pipeline.clean import clean_rows
from pipeline.process import process_rows
from pipeline.store import store_rows
from pipeline.serve import build_pipeline_summary


class PipelineRunError(Exception):
    """Raised when a pipeline stage fails."""


def run_pipeline(file_storage, farm_area_resolver):
    stage_results = {}

    def execute_stage(name, function, *args):
        started = perf_counter()

        try:
            result = function(*args)
            result["duration_seconds"] = round(
                perf_counter() - started, 4
            )
            if "status" not in result:
                result["status"] = "completed"
            stage_results[name] = result
            return result

        except Exception as exc:
            stage_results[name] = {
                "status": "failed",
                "records_in": 0,
                "records_out": 0,
                "rejected_count": 0,
                "duration_seconds": round(
                    perf_counter() - started, 4
                ),
                "error": str(exc),
            }
            raise PipelineRunError(
                f"Pipeline failed during {name}."
            ) from exc

    acquired = execute_stage("Acquire", acquire_csv, file_storage)
    validated = execute_stage("Validate", validate_csv, acquired)
    cleaned = execute_stage("Clean", clean_rows, validated)
    processed = execute_stage(
        "Process", process_rows, cleaned, farm_area_resolver
    )
    stored = execute_stage("Store", store_rows, processed)

    stage_results["Store"] = dict(stage_results["Store"])
    stage_results["Store"]["rejected_count"] = len(
        stored.get("rejected_rows", [])
    )
    stage_results["Store"]["status"] = (
        "completed"
        if stored["status"] == "success"
        else "cancelled"
    )
    stage_results["Store"]["error"] = (
        None if stored["status"] == "success"
        else stored.get("message")
    )

    serve_started = perf_counter()
    initial_summary = build_pipeline_summary(stage_results)

    stage_results["Serve"] = {
        "status": "completed",
        "records_in": len(stage_results),
        "records_out": len(initial_summary["stages"]),
        "rejected_count": 0,
        "duration_seconds": round(
            perf_counter() - serve_started, 4
        ),
    }

    summary = build_pipeline_summary(stage_results)

    return {
        "status": (
            "completed"
            if stored["status"] == "success"
            else "cancelled"
        ),
        "summary": summary,
        "stages": stage_results,
        "storage_result": stored,
    }


