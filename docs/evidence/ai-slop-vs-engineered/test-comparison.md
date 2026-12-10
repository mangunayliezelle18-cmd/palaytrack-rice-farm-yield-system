# PalayTrack Unit Test Comparison

## Engineered version

Command:

```text
python -m pytest -q tests
```

Actual result: **31 passed, 3 warnings**.

The suite was run from the project root and uses the test fixture in `tests/conftest.py`, including an in-memory SQLite database. The production database was not read for test state or modified.

Relevant warning names:

- `tests/test_app.py::test_season_details_filters_records_by_season_and_owner`
- `tests/test_app.py::test_empty_season_details`
- `tests/test_app.py::test_cost_add_rejects_nonfinite_amount`

Each warning reports SQLAlchemy's legacy `Query.get()` API as deprecated.

## AI-Slop version

**Not Applicable / Not Verified**

No authentic AI-Slop implementation or test suite was found, so no comparable test names or baseline results are available. No test result was fabricated.

## Instructor testing guidance

For the engineered implementation:

1. Activate or locate the project virtual environment.
2. Run `python -m pytest -q tests`.
3. Confirm test database isolation. `tests/conftest.py` creates and destroys an in-memory SQLite database.
4. Do not run the test suite against the production database.

For a future authentic Slop version:

1. Preserve the historical implementation in a separate folder or branch.
2. Run only in an isolated environment and with temporary database data.
3. Record the exact command, file name, pass/fail counts, and test names.
4. Compare the same behaviors without modifying either implementation.
