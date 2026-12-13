# PalayTrack CSV Processing Pipeline

## 1. Introduction

PalayTrack has a standalone six-stage CSV processing pipeline for acquiring, validating, cleaning, processing, and storing rice farm production records. It also generates a summary of the pipeline execution.

The pipeline consists of six stages:

1. Acquire
2. Validate
3. Clean
4. Process
5. Store
6. Serve

The stages are coordinated by `pipeline/run.py`.

PalayTrack also has a separate website CSV import implementation in `app/routes.py`. The website import and standalone pipeline are separate processing flows and should not be treated as one implementation.

## 2. Pipeline Flowchart

The flowchart represents the standalone CSV processing pipeline.

```mermaid
flowchart TD
    A[CSV Input] --> B[Acquire]
    B --> C[Validate]
    C -->|Valid Records| D[Clean]
    C -->|Invalid Records| X[Rejected Records]
    D -->|Clean Records| E[Process]
    D -->|Duplicate Records| X
    E --> F[Store]
    F -->|Successful Storage| G[(Application Database)]
    F -->|Cancelled or Failed| H[Execution Result]
    G --> I[Serve]
    H --> I
    I --> J[Pipeline Execution Summary]
```

## 3. Pipeline Stages

1. **Acquire** — Reads the CSV file using UTF-8 with BOM support, checks file availability, and verifies that the file contains data and headers.

2. **Validate** — Checks required headers, required text fields, numeric values, year, and date values. Separates valid and rejected records while preserving row information.

3. **Clean** — Trims unnecessary whitespace, normalizes records for duplicate detection, and separates duplicate records from clean records.

4. **Process** — Uses the supplied `farm_area_resolver` to resolve farm area, validates that the area is greater than zero, and calculates yield per hectare and cost per hectare to two decimal places.

5. **Store** — Matches existing Farmer, Farm, and Season records, checks for duplicate FarmRecord entries, creates applicable FarmRecord and InputCost records, and commits or rolls back database operations.

6. **Serve** — Builds the execution summary, including stage names, statuses, records in and out, rejected record counts, execution durations, stage count, and overall status.

## 4. Python Files Used

The standalone pipeline is implemented in the `pipeline/` package.

| File | Responsibility |
|---|---|
| `pipeline/acquire.py` | Reads and acquires CSV input records. |
| `pipeline/validate.py` | Validates required fields, numeric values, years, and dates. |
| `pipeline/clean.py` | Trims text values and detects duplicate records. |
| `pipeline/process.py` | Resolves farm area and calculates production metrics. |
| `pipeline/store.py` | Matches database records and stores processed data. |
| `pipeline/serve.py` | Builds the pipeline execution summary. |
| `pipeline/run.py` | Orchestrates the six stages and records execution durations. |

The website CSV import is separately implemented in `app/routes.py`, through the `/import` POST route and its `csv_import()` function.

## 5. Pipeline Execution

The standalone pipeline runner is implemented in `pipeline/run.py`.

It executes Acquire, Validate, Clean, Process, Store, and Serve in order. The runner passes the output of each stage to the next stage and measures execution durations using `perf_counter`.

Unexpected execution errors are handled through `PipelineRunError`. A pipeline execution may also be cancelled when storage conditions are not satisfied.

A cancelled execution is distinct from an unexpected execution exception. The final summary may report a failed stage status when the Store stage was not completed, even when the top-level execution result is cancelled.

## 6. Data Validation and Storage

The standalone pipeline validates CSV records before database storage.

The storage process:

- Matches an existing Farmer.
- Matches a Farm belonging to that Farmer.
- Matches a Season using its name and year.
- Checks for duplicate FarmRecord entries.
- Creates a FarmRecord for accepted processed data.
- Creates an InputCost record when the imported input cost is greater than zero.
- Commits successful database operations.
- Rolls back database changes when storage fails.

The pipeline uses existing Farmer, Farm, and Season records. It does not create missing related records.

Storage is cancelled when rejected records are present or when there are no valid processed records available.

## 7. Website CSV Import vs. Standalone Pipeline

PalayTrack has two separate CSV processing implementations.

### Website CSV Import

- File: `app/routes.py`
- Route: `/import`
- Method: `POST`
- Function: `csv_import()`
- Access: Administrator and Staff
- Performs its own CSV validation, database matching, duplicate detection, and database insertion.

### Standalone CSV Pipeline

- Package: `pipeline/`
- Entry point: `pipeline/run.py`
- Uses six stages: Acquire, Validate, Clean, Process, Store, and Serve.
- Has its own validation, cleaning, processing, storage, and execution summary logic.

The reviewed application files did not identify a direct invocation of `run_pipeline()`, `process_rows()`, `store_rows()`, or `farm_area_resolver` from the Flask application. This observation is limited to the reviewed files and search patterns.

## 8. Current Implementation

The standalone CSV pipeline implements six stages: Acquire, Validate, Clean, Process, Store, and Serve.

The Serve stage generates a pipeline execution summary. It does not represent an HTTP endpoint, a dedicated monitoring dashboard, or a visualization stage.

The standalone pipeline and website CSV import are separate implementations. Their validation and storage logic should be documented independently.

This document describes the reviewed implementation and should be updated whenever the corresponding pipeline code changes.