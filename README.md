4 BSIT - C - Python Project 
Mangunay, Liezelle P.
Pridas, Jubelle Kate A.
Flores, Jenny S.


# PalayTrack — Rice Farm Yield Management System

PalayTrack is a Flask-based web application for managing rice farmers, farms, cropping seasons, harvest records, input costs, notifications, user settings, and farm-production analytics.

- **Live application:** https://palaytrack-rice-farm-yield-system.onrender.com
- **Source repository:** https://github.com/mangunayliezelle18-cmd/palaytrack-rice-farm-yield-system
- **Backend:** Python 3.11+ / Flask
- **Database:** SQLite for local development; PostgreSQL is supported through `DATABASE_URL`.
- **Hosting:** Render (the service may sleep on the free plan; check the hosting dashboard for current database-plan limits).

> The live URL and repository are project details supplied by the project owner. A successful live end-to-end check is not claimed by this README.

## 1. Project overview

### Problem
Rice-farm information can become difficult to organize when farmer profiles, farms, cropping seasons, harvest results, and input expenses are stored separately or tracked manually.

### Objectives

- Keep farmer, farm, season, harvest, and input-cost information in one application.
- Provide dashboards and analytics for operational monitoring.
- Restrict information and actions according to user roles.
- Support CSV import and export for harvest records.
- Provide a JSON REST API for harvest-record operations.

### Intended users

- **Administrator:** manages application users and operational data.
- **Staff:** manages farm operations and harvest records within the permissions implemented by the application.
- **Farm Owner:** views information scoped to the farmer profile linked to their account.

## 2. Features

- Login, logout, password hashing, CSRF-protected browser forms, active-account checks, and role-based access for Administrator, Staff, and Farm Owner.
- Dashboard summaries and role-scoped views.
- Farmer, rice field/farm, and cropping-season management.
- Harvest-record listing, filtering, pagination, create/update/delete workflows, and input-cost recording.
- CSV and XLSX harvest import, including UTF-8 BOM and comma/semicolon CSV delimiters, supported date formats, number separators, validation, duplicate checks, and creation of missing Farmer/Farm/Season records after all rows pass validation. Creating a new Farm requires a positive `Area (ha)` value.
- Multi-format report export: CSV, Excel (`.xlsx`), JSON, PDF, and print-ready HTML. The backward-compatible `/reports/csv` route remains available; the format selector uses `/reports/export?format=csv|xlsx|json|pdf|print`.
- Rice-variety analytics, including production and trend charts and variety breakdowns for farmer, farm, and season views.
- Notifications and personal/system settings.
- System architecture page at `/architecture`, plus the standalone document at `docs/architecture.html`.
- Authenticated JSON API endpoints under `/api/records`.
- A separate six-stage CSV processing package: Acquire, Validate, Clean, Process, Store, and Serve.

Actual screenshots used in the Architecture comparison are stored in `app/static/images/evidence/`. The `old/` folder contains the earlier project's Login, Dashboard, and Analytics screenshots; `current/` contains the current PalayTrack Login, Dashboard, and Analytics screenshots. No Current Rice Fields screenshot is included. The older project is designated by the project owner as the AI Slop / Initial Version for presentation; the earlier archive itself does not independently prove AI authorship.

## 3. Technology stack

| Area | Technology |
|---|---|
| Language | Python 3.11+ |
| Web framework | Flask 3.x |
| ORM / database access | Flask-SQLAlchemy, SQLAlchemy |
| Authentication | Flask-Login, Werkzeug password hashing |
| Templates / frontend | Jinja2, HTML, CSS, JavaScript, Bootstrap-based styling |
| Data processing | Pandas |
| Charts | Matplotlib |
| Local database | SQLite |
| Hosted database support | PostgreSQL via Psycopg 3 |
| WSGI server | Gunicorn |
| Tests | pytest |
| Configuration | python-dotenv and environment variables |

The dependency declarations are in [`requirements.txt`](requirements.txt). Install from that file rather than relying on a manually maintained package list.

## 4. System architecture

The application uses a Flask application factory, route blueprints, SQLAlchemy models, service modules, Jinja templates, and static frontend assets. The main web request flow is:

```mermaid
flowchart LR
    U[Users: Administrator / Staff / Farm Owner] --> W[Web interface: Jinja templates, forms, filters]
    W --> F[Flask app: authentication, CSRF, role checks, routes and REST API]
    F --> S[Application services: farm workflows, analytics, charts, import/export]
    S --> O[SQLAlchemy ORM]
    O --> D[(SQLite locally / PostgreSQL through DATABASE_URL)]
```

The standalone CSV pipeline is a separate path. The website's `/reports/import` route does not invoke `pipeline/run.py`.

### Visual comparison evidence

The earlier version is labeled **AI Slop / Initial Version** for the project presentation, and the current version is labeled **Engineered PalayTrack**. The older archive does not contain prompt history or independent authorship records; the comparison therefore focuses on verifiable source-code and interface differences.

| Screen | AI Slop / Initial Version | Engineered PalayTrack / Current Version |
|---|---|---|
| Login | ![Earlier login](app/static/images/evidence/old/old-login.webp) | ![Current login](app/static/images/evidence/current/current-login.webp) |
| Dashboard | ![Earlier dashboard](app/static/images/evidence/old/old-dashboard.webp) | ![Current dashboard](app/static/images/evidence/current/current-dashboard.webp) |
| Analytics | ![Earlier analytics](app/static/images/evidence/old/old-analytics.webp) | ![Current analytics](app/static/images/evidence/current/current-analytics.webp) |

No Current Rice Fields screenshot is included in this comparison, as requested. Rice Field Management remains a documented PalayTrack feature. See [`app/static/images/evidence/README.md`](app/static/images/evidence/README.md) for screenshot organization and notes.

See [`app/templates/architecture.html`](app/templates/architecture.html) for the in-app architecture page and [`docs/architecture.html`](docs/architecture.html) for a standalone version.

## 5. Data processing pipeline

The repository contains a modular CSV-processing pipeline in `pipeline/`. The stages are called sequentially by `pipeline/run.py`:

| Stage | Module | Responsibility |
|---|---|---|
| Acquire | `pipeline/acquire.py` | Read the uploaded CSV and collect source rows. |
| Validate | `pipeline/validate.py` | Check required fields and validate values, dates, and numeric inputs. |
| Clean | `pipeline/clean.py` | Normalize valid row values and preserve source row numbers. |
| Process | `pipeline/process.py` | Resolve related farm/season data and prepare records for storage. |
| Store | `pipeline/store.py` | Validate related objects and persist prepared records transactionally. |
| Serve | `pipeline/serve.py` | Build a stage summary with status and record counts. |

The runner records per-stage results, including record counts and errors. The pipeline modules are present in the repository; a separate deployed Pipeline monitoring page is not documented as available in this project copy.

```mermaid
flowchart LR
    A[Acquire CSV] --> B[Validate]
    B --> C[Clean]
    C --> D[Process]
    D --> E[Store]
    E --> F[Serve summary]
    B -. invalid rows / errors .-> X[Stage result]
    E -. rejected rows / rollback .-> X
```

Run pipeline tests with:

```powershell
python -m pytest -q tests/test_pipeline.py
```

## 6. REST API

The API is registered under `/api` in `app/api.py`. It uses session authentication and returns JSON. Farm Owner record queries are scoped to the farmer linked to the current account. Creating and updating records are restricted to Administrator and Staff roles.

| Method | Path | Purpose | Success status | Access |
|---|---|---|---:|---|
| GET | `/api/records` | List accessible harvest records | 200 | Authenticated roles; Farm Owner is scoped |
| GET | `/api/records/<record_id>` | Retrieve one accessible harvest record | 200 | Authenticated roles; Farm Owner is scoped |
| POST | `/api/records` | Create a harvest record | 201 | Administrator, Staff |
| PUT | `/api/records/<record_id>` | Update a harvest record | 200 | Administrator, Staff |

### POST/PUT JSON body

Required fields: `farm_id`, `season_id`, `rice_variety`, and `harvested_kg`.

Optional fields: `planting_date`, `harvest_date`, and `notes`.

```json
{
  "farm_id": 1,
  "season_id": 1,
  "rice_variety": "NSIC Rc 222",
  "harvested_kg": 4200,
  "planting_date": "2026-06-01",
  "harvest_date": "2026-10-15",
  "notes": "Sample request"
}
```

Dates use `YYYY-MM-DD`. Harvest weight must be a finite, non-negative number. The API checks that referenced farms and seasons exist and prevents Farm Owners from accessing another farmer's farm.

### Response and errors

Successful responses use a JSON object with `success: true`; record data is returned in `data`. API errors use this shape:

```json
{
  "success": false,
  "error": {
    "message": "Harvest record not found.",
    "status": 404
  }
}
```

Implemented error cases include `400` invalid payload, `401` unauthenticated API request, `403` forbidden role/resource, `404` missing record/farm/season, `415` unsupported content type, and `500` persistence failure. `409` and `204` are not currently used by the implemented API routes.

The API currently uses the application's login session; it is not a token-authenticated public API. Use an authenticated session and `Content-Type: application/json` for POST/PUT requests.

## 7. External API integrations

This project copy does not contain a configured third-party HTTP API integration. No external API key is required by the application code. Do not describe a third-party API as integrated until a backend client, timeout/fallback behavior, documentation, and mocked tests have been added and verified.

## 8. Installation and local development

### Requirements

- Python 3.11 or later
- Git (if cloning the repository)
- Windows PowerShell or another terminal with Python available

### Windows PowerShell

```powershell
git clone https://github.com/mangunayliezelle18-cmd/palaytrack-rice-farm-yield-system.git
cd palaytrack-rice-farm-yield-system
py -3.11 -m venv venv311
.\venv311\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create a local `.env` file (do not commit it) with a development secret and optional local database path:

```text
ENVIRONMENT=development
SECRET_KEY=replace-this-with-a-long-random-local-secret
DATABASE_URL=sqlite:///instance/rice_farm.db
```

Generate a suitable random secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `SECRET_KEY`. Then start the application:

```powershell
python run.py
```

Open `http://127.0.0.1:5001` in a browser. The application creates its configured database tables when the app is initialized. For a brand-new empty database only, create an initial administrator through the interactive CLI. If you restored an existing database with user accounts, skip this command:

```powershell
python -m flask --app run:app create-admin
```

Do not run demo seeding or migration scripts against a database containing real records unless you have a verified backup and understand the script's effects.

## 9. Environment variables

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | Required in production | Flask session-signing secret. Production startup rejects a missing or short key. |
| `ENVIRONMENT` | Recommended | Set to `development` locally or `production` when hosted. |
| `DATABASE_URL` | Optional | SQLAlchemy connection URL. If omitted, the app uses local SQLite. PostgreSQL URLs are normalized for Psycopg 3. |
| `PORT` | Hosting/runtime | Port used by the Gunicorn command; local `run.py` defaults to 5001. |

There is no `.env.example` file in this project archive. Create `.env` locally using the example above, and never commit real credentials or database URLs.

## 10. Database and sample data

The SQLAlchemy models define these main entities:

- `User`
- `Farmer`
- `Farm`
- `Season`
- `FarmRecord`
- `InputCost`
- `Notification`
- `UserPreference`
- `SystemSetting`

The main relationships include farmer-to-farms, farm-to-harvest-records, season-to-harvest-records, and harvest-record-to-input-costs. A user can be linked to a farmer profile and has user-preference data.

For an existing local installation, preserve its SQLite database before switching project folders. If you need to carry existing local accounts and records into a new extracted copy, copy a verified backup to `instance/rice_farm.db` **before the first app startup**. Do not create a new administrator or run demo seeding against a database that already contains real records. SQLite files, `.env`, and virtual environments are intentionally excluded from this source package and ignored by Git. Do not commit a local production database to the repository.

The repository includes `seed_demo.py` for demonstration data. Review that script before running it; it is not a production migration and must not be used on a live database containing real records. This README does not claim that every role or main table already has 20 or more seeded records. Check the target database before presenting sample-data counts.

## 11. Testing

Install dependencies first, then run:

```powershell
python -m pytest -v
```

Or run the individual suites:

```powershell
python -m pytest -v tests/test_app.py
python -m pytest -v tests/test_api.py
python -m pytest -v tests/test_pipeline.py
```

The repository contains tests for application routes and workflows, role access, CSRF behavior, analytics, CSV workflows, API behavior, and pipeline stages. Test totals and pass/fail results can change with source revisions and dependency versions. No current-run test result or coverage percentage is asserted in this README; record the output from the exact project version being submitted.

## 12. Deployment

The repository includes a `Procfile` that starts Gunicorn with `run:app`. The project owner has provided this Render service URL:

`https://palaytrack-rice-farm-yield-system.onrender.com`

The deployed environment is expected to use a PostgreSQL `DATABASE_URL` and a production `SECRET_KEY`. Configure these as private Render environment variables; do not put their values in source control or this README.

General Render setup for this repository:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn run:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
- **Environment:** `ENVIRONMENT=production`, plus `SECRET_KEY` and `DATABASE_URL`.

Before relying on a deployment, verify the public URL, login, role-specific workflows, database persistence after restart/redeploy, and API endpoints against the live service. Free-tier availability, sleep behavior, storage persistence, and database expiration are controlled by the provider and can change; check the current Render dashboard and plan terms.

## 13. Course-topic implementation map

| Topic | Related implementation |
|---|---|
| Python modules and functions | `app/`, `pipeline/`, and `tests/` packages |
| Web framework / routing | `app/__init__.py`, `app/routes.py`, `app/api.py` |
| Relational database / ORM | `app/models.py`, `app/extensions.py` |
| Authentication | Flask-Login setup in `app/__init__.py` and login routes in `app/routes.py` |
| Authorization | Role checks and Farm Owner scoping in `app/routes.py` and `app/api.py` |
| Input validation | Form handlers in `app/routes.py`, JSON validation in `app/api.py`, CSV validation in `pipeline/validate.py` |
| Data processing | `pipeline/acquire.py`, `clean.py`, `process.py`, `store.py` |
| Data analysis | `app/services/analytics_service.py` |
| Data visualization | `app/services/chart_service.py` and analytics templates |
| REST API | `app/api.py` |
| Software testing | `tests/test_app.py`, `tests/test_api.py`, `tests/test_pipeline.py` |
| Deployment | `Procfile`, `app/config.py`, and environment configuration |

## 14. AI tools disclosure

AI-assisted tools may have been used during development for code review, troubleshooting, documentation, and implementation support. The repository owner remains responsible for reviewing, testing, and explaining the submitted code. No unsupported claim is made here about the provenance of earlier project versions.

## 15. Contributors

- **Repository owner:** [mangunayliezelle18-cmd](https://github.com/mangunayliezelle18-cmd)

Add other contributors only when their identities and contributions can be confirmed from the repository's commit history or project records.
