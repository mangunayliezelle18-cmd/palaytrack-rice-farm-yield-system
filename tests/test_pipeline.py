import unittest
import io

from werkzeug.datastructures import FileStorage

from pipeline.acquire import acquire_csv, AcquisitionError
from pipeline.validate import validate_csv, ValidationError, REQUIRED_HEADERS


class TestAcquireStage(unittest.TestCase):

    def test_acquires_valid_csv(self):
        content = ",".join(REQUIRED_HEADERS) + "\n"
        upload = FileStorage(
            stream=io.BytesIO(content.encode("utf-8")),
            filename="records.csv"
        )

        result = acquire_csv(upload)

        self.assertEqual(result["filename"], "records.csv")
        self.assertEqual(result["records_in"], 0)
        self.assertEqual(result["headers"], REQUIRED_HEADERS)

    def test_rejects_missing_file(self):
        with self.assertRaises(AcquisitionError):
            acquire_csv(None)

    def test_rejects_empty_file(self):
        upload = FileStorage(
            stream=io.BytesIO(b""),
            filename="empty.csv"
        )

        with self.assertRaises(AcquisitionError):
            acquire_csv(upload)


class TestValidateStage(unittest.TestCase):

    def setUp(self):
        self.valid_row = {
            "Farmer": "Juan Dela Cruz",
            "Farm": "North Farm",
            "Location": "Tarlac",
            "Area (ha)": "2",
            "Season": "Dry Season",
            "Year": "2026",
            "Rice variety": "NSIC Rc222",
            "Planting date": "2026-01-01",
            "Harvest date": "2026-04-01",
            "Harvest (kg)": "5000",
            "Input cost (PHP)": "10000",
        }

    def test_accepts_valid_row(self):
        result = validate_csv({
            "headers": REQUIRED_HEADERS,
            "rows": [self.valid_row],
        })

        self.assertEqual(result["records_out"], 1)
        self.assertEqual(result["rejected_count"], 0)
        self.assertEqual(
            result["valid_rows"][0]["_pipeline_row_number"], 2
        )

    def test_rejects_missing_required_value(self):
        row = dict(self.valid_row)
        row["Farmer"] = ""

        result = validate_csv({
            "headers": REQUIRED_HEADERS,
            "rows": [row],
        })

        self.assertEqual(result["records_out"], 0)
        self.assertIn("Farmer is required", result["rejected_rows"][0]["reasons"])

    def test_accepts_zero_harvest_and_zero_cost_boundary(self):
        row = dict(self.valid_row)
        row["Harvest (kg)"] = "0"
        row["Input cost (PHP)"] = "0"

        result = validate_csv({
            "headers": REQUIRED_HEADERS,
            "rows": [row],
        })

        self.assertEqual(result["records_out"], 1)

    def test_raises_for_missing_headers(self):
        with self.assertRaises(ValidationError):
            validate_csv({
                "headers": ["Farmer", "Farm"],
                "rows": [],
            })


if __name__ == "__main__":
    unittest.main()
class TestCleanStage(unittest.TestCase):

    def test_removes_duplicate_rows(self):
        from pipeline.clean import clean_rows

        row = {"Farmer": "Juan", "Farm": "North"}
        result = clean_rows({
            "valid_rows": [
                dict(row, _pipeline_row_number=2),
                dict(row, _pipeline_row_number=3),
            ],
            "rejected_rows": [],
        })

        self.assertEqual(result["records_out"], 1)
        self.assertEqual(result["rejected_count"], 1)
        self.assertEqual(result["rejected_rows"][0]["row_number"], 3)

    def test_keeps_distinct_rows(self):
        from pipeline.clean import clean_rows

        result = clean_rows({
            "valid_rows": [
                {"Farmer": "Juan", "_pipeline_row_number": 2},
                {"Farmer": "Pedro", "_pipeline_row_number": 3},
            ],
            "rejected_rows": [],
        })

        self.assertEqual(result["records_out"], 2)

    def test_empty_input_boundary(self):
        from pipeline.clean import clean_rows

        result = clean_rows({
            "valid_rows": [],
            "rejected_rows": [],
        })

        self.assertEqual(result["records_out"], 0)


class TestProcessStage(unittest.TestCase):

    def test_computes_yield_and_cost_per_hectare(self):
        from pipeline.process import process_rows

        row = {
            "Harvest (kg)": "5000",
            "Input cost (PHP)": "10000",
            "_pipeline_row_number": 2,
        }

        result = process_rows(
            {"cleaned_rows": [row], "rejected_rows": []},
            lambda item: 2.0,
        )

        processed = result["processed_rows"][0]
        self.assertEqual(processed["Yield (kg/ha)"], 2500.0)
        self.assertEqual(processed["Cost per hectare (PHP)"], 5000.0)

    def test_rejects_zero_farm_area(self):
        from pipeline.process import process_rows

        row = {
            "Harvest (kg)": "5000",
            "Input cost (PHP)": "10000",
            "_pipeline_row_number": 4,
        }

        result = process_rows(
            {"cleaned_rows": [row], "rejected_rows": []},
            lambda item: 0,
        )

        self.assertEqual(result["records_out"], 0)
        self.assertEqual(result["rejected_rows"][0]["row_number"], 4)

    def test_zero_harvest_and_cost_boundary(self):
        from pipeline.process import process_rows

        row = {
            "Harvest (kg)": "0",
            "Input cost (PHP)": "0",
            "_pipeline_row_number": 2,
        }

        result = process_rows(
            {"cleaned_rows": [row], "rejected_rows": []},
            lambda item: 1.0,
        )

        self.assertEqual(result["processed_rows"][0]["Yield (kg/ha)"], 0)
        self.assertEqual(
            result["processed_rows"][0]["Cost per hectare (PHP)"], 0
        )


class TestStoreStage(unittest.TestCase):

    def test_cancels_when_rejected_rows_exist(self):
        from pipeline.store import store_rows

        result = store_rows({
            "processed_rows": [{"Farmer": "Juan"}],
            "rejected_rows": [
                {"row_number": 2, "reasons": ["Invalid row"]},
            ],
        })

        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(result["records_out"], 0)
        self.assertEqual(result["stored_count"], 0)

    def test_cancels_when_no_records_exist(self):
        from pipeline.store import store_rows

        result = store_rows({
            "processed_rows": [],
            "rejected_rows": [],
        })

        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(result["records_out"], 0)


class TestServeStage(unittest.TestCase):

    def test_builds_stage_summary(self):
        from pipeline.serve import build_pipeline_summary

        result = build_pipeline_summary({
            "Acquire": {
                "status": "completed",
                "records_in": 5,
                "records_out": 5,
                "rejected_count": 0,
                "duration_seconds": 0.01,
            },
            "Validate": {
                "status": "completed",
                "records_in": 5,
                "records_out": 4,
                "rejected_count": 1,
                "duration_seconds": 0.02,
            },
        })

        self.assertEqual(result["total_stages"], 2)
        self.assertEqual(result["overall_status"], "completed")
        self.assertEqual(result["stages"][1]["records_out"], 4)

    def test_marks_failed_stage(self):
        from pipeline.serve import build_pipeline_summary

        result = build_pipeline_summary({
            "Acquire": {"status": "failed"},
        })

        self.assertEqual(result["overall_status"], "failed")



class TestPipelineRunner(unittest.TestCase):

    def test_runs_all_stages_in_order(self):
        from unittest.mock import patch, MagicMock
        from pipeline.run import run_pipeline

        acquired = {"headers": [], "rows": [], "records_in": 0}
        validated = {"valid_rows": [], "rejected_rows": []}
        cleaned = {"cleaned_rows": [], "rejected_rows": []}
        processed = {"processed_rows": [], "rejected_rows": []}
        stored = {
            "status": "success",
            "stored_count": 0,
            "records_in": 0,
            "records_out": 0,
            "rejected_rows": [],
            "message": "Import completed.",
        }

        with patch("pipeline.run.acquire_csv", return_value=acquired) as acquire, \
             patch("pipeline.run.validate_csv", return_value=validated) as validate, \
             patch("pipeline.run.clean_rows", return_value=cleaned) as clean, \
             patch("pipeline.run.process_rows", return_value=processed) as process, \
             patch("pipeline.run.store_rows", return_value=stored) as store:

            result = run_pipeline(MagicMock(), lambda row: 1)

        self.assertEqual(
            [acquire.call_count, validate.call_count, clean.call_count,
             process.call_count, store.call_count],
            [1, 1, 1, 1, 1]
        )
        self.assertEqual(result["status"], "completed")
        self.assertIn("Serve", result["stages"])
        self.assertEqual(result["summary"]["total_stages"], 6)

    def test_wraps_acquisition_failure(self):
        from unittest.mock import patch, MagicMock
        from pipeline.run import run_pipeline, PipelineRunError

        with patch(
            "pipeline.run.acquire_csv",
            side_effect=ValueError("Invalid upload")
        ):
            with self.assertRaises(PipelineRunError) as context:
                run_pipeline(MagicMock(), lambda row: 1)

        self.assertIn("Acquire", str(context.exception))

    def test_returns_cancelled_when_store_rejects_records(self):
        from unittest.mock import patch, MagicMock
        from pipeline.run import run_pipeline

        acquired = {"headers": [], "rows": [], "records_in": 0}
        validated = {"valid_rows": [], "rejected_rows": []}
        cleaned = {"cleaned_rows": [], "rejected_rows": []}
        processed = {
            "processed_rows": [],
            "rejected_rows": [
                {"row_number": 2, "reasons": ["Invalid record"]}
            ],
        }
        stored = {
            "status": "cancelled",
            "stored_count": 0,
            "records_in": 0,
            "records_out": 0,
            "rejected_rows": processed["rejected_rows"],
            "message": "Import cancelled. No records were saved.",
        }

        with patch("pipeline.run.acquire_csv", return_value=acquired), \
             patch("pipeline.run.validate_csv", return_value=validated), \
             patch("pipeline.run.clean_rows", return_value=cleaned), \
             patch("pipeline.run.process_rows", return_value=processed), \
             patch("pipeline.run.store_rows", return_value=stored):

            result = run_pipeline(MagicMock(), lambda row: 1)

        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(result["storage_result"]["stored_count"], 0)
        self.assertEqual(result["stages"]["Store"]["status"], "cancelled")



class TestStoreDatabaseStage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from app import create_app
        from app.extensions import db

        class StoreTestConfig:
            TESTING = True
            SECRET_KEY = "store-test"
            SQLALCHEMY_DATABASE_URI = "sqlite://"
            SQLALCHEMY_TRACK_MODIFICATIONS = False

        cls.app = create_app(StoreTestConfig)
        cls.context = cls.app.app_context()
        cls.context.push()
        db.drop_all()
        db.create_all()

    @classmethod
    def tearDownClass(cls):
        from app.extensions import db

        db.session.remove()
        db.drop_all()
        cls.context.pop()

    def setUp(self):
        from app.extensions import db
        from app.models import Farmer, Farm, Season

        db.session.remove()
        db.drop_all()
        db.create_all()

        farmer = Farmer(full_name="Juan Dela Cruz")
        db.session.add(farmer)
        db.session.flush()

        farm = Farm(
            name="North Farm",
            location="Tarlac",
            area_hectares=2.0,
            farmer_id=farmer.id,
        )
        season = Season(name="Dry Season", year=2026)

        db.session.add_all([farm, season])
        db.session.commit()

    def valid_row(self):
        return {
            "Farmer": "Juan Dela Cruz",
            "Farm": "North Farm",
            "Season": "Dry Season",
            "Year": "2026",
            "Rice variety": "NSIC Rc222",
            "Planting date": "2026-01-01",
            "Harvest date": "2026-04-01",
            "Harvest (kg)": "5000",
            "Input cost (PHP)": "10000",
            "_pipeline_row_number": 7,
        }

    def test_successfully_stores_record_and_cost(self):
        from pipeline.store import store_rows
        from app.models import FarmRecord, InputCost

        result = store_rows({
            "processed_rows": [self.valid_row()],
            "rejected_rows": [],
        })

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["stored_count"], 1)
        self.assertEqual(FarmRecord.query.count(), 1)
        self.assertEqual(InputCost.query.count(), 1)
        self.assertEqual(InputCost.query.first().amount, 10000)

    def test_rejects_duplicate_record(self):
        from pipeline.store import store_rows
        from app.models import FarmRecord

        row = self.valid_row()

        first = store_rows({
            "processed_rows": [row],
            "rejected_rows": [],
        })
        second = store_rows({
            "processed_rows": [row],
            "rejected_rows": [],
        })

        self.assertEqual(first["status"], "success")
        self.assertEqual(second["status"], "cancelled")
        self.assertEqual(FarmRecord.query.count(), 1)

    def test_cancels_when_farmer_is_missing(self):
        from pipeline.store import store_rows
        from app.models import FarmRecord

        row = self.valid_row()
        row["Farmer"] = "Unknown Farmer"

        result = store_rows({
            "processed_rows": [row],
            "rejected_rows": [],
        })

        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(FarmRecord.query.count(), 0)
        self.assertEqual(result["rejected_rows"][0]["row_number"], 2)

    def test_rolls_back_when_commit_fails(self):
        from unittest.mock import patch
        from pipeline.store import store_rows, StorageError
        from app.extensions import db
        from app.models import FarmRecord, InputCost

        with patch(
            "pipeline.store.db.session.commit",
            side_effect=RuntimeError("Simulated database failure"),
        ):
            with self.assertRaises(StorageError):
                store_rows({
                    "processed_rows": [self.valid_row()],
                    "rejected_rows": [],
                })

        self.assertEqual(FarmRecord.query.count(), 0)
        self.assertEqual(InputCost.query.count(), 0)


