# PalayTrack Rice Farm Yield Management System

PalayTrack is a role-aware Flask application for managing rice farmers, farms, cropping seasons, harvest records, input costs, notifications, settings, and production analytics.

**Live URL:** Not deployed yet
<br>**Repository:** [GitHub - PalayTrack](https://github.com/mangunayliezelle18-cmd/palaytrack-rice-farm-yield-system)
<br>
**Badges:** No verified CI, coverage, release, or deployment badge is claimed.

## 1. Project Title, Description, Live URL, and Badges

**Project title:** PalayTrack Rice Farm Yield Management System
<br>**Description:** A server-rendered Flask/SQLAlchemy management system for rice farm operations.
<br>**Live URL:** Not deployed yet
<br>
**Badges:** None verified.

## 2. Problem, Objectives, and Intended Users

### Problem
Rice farm operations need organized records for farmers, fields, seasons, harvest production, input spending, and role-scoped reporting.

### Objectives
- Record and retrieve farmers, farms, seasons, harvest records, and input costs.
- Provide role-aware dashboards and analytics.
- Support CSV import/export.
- Provide notifications and personal/system settings.
- Protect actions with authentication, CSRF validation, and role checks.

### Intended users
- **Administrator:** full management and account administration.
- **Staff:** operational management subject to role restrictions.
- **Farm Owner:** records and views scoped to the linked farmer.

## 3. Features with Screenshots

- Authentication and role-based access.
- Dashboard and role-scoped harvest summaries.
- Farmer and rice field management.
- Cropping-season management and season details.
- Harvest record search, filtering, sorting, editing, deletion, and CSV workflows.
- Input-cost management.
- Analytics with weighted yield, totals, trends, and charts.
- Notifications and personal/system settings.
- Architecture documentation and system status legend.

![Dashboard - desktop](docs/evidence/ai-slop-vs-engineered/engineered/dashboard-desktop-1366x768.png)
<br>
![Harvest Records - desktop](docs/evidence/ai-slop-vs-engineered/engineered/harvest-records-desktop-1366x768.png)

The screenshots are from the current engineered implementation using isolated fictional demonstration data at 1366 × 768. No production records are shown.

## 4. Technology Stack and Dependencies

- Python 3.10 or later
- Flask 3.x
- Flask-SQLAlchemy 3.x
- Flask-Login
- Werkzeug password hashing
- SQLAlchemy
- Pandas
- Matplotlib
- Jinja2 templates
- Bootstrap 5
- Gunicorn
- pytest
- python-dotenv
- SQLite for local development

Exact minimum dependency declarations are in [requirements.txt](requirements.txt).

## 5. Architecture

- **Frontend:** Jinja HTML templates, Bootstrap 5, shared CSS, static images, and browser form submissions.
- **Backend:** Flask application factory, blueprints/routes, Flask-Login, analytics service, chart service, and CSRF validation.
- **Data:** SQLAlchemy models over SQLite for local use.
- **Hosting:** Local Flask or Gunicorn through `Procfile`; deployment status is unverified.
- **External APIs:** None integrated.

See [System Architecture page](app/templates/architecture.html) and [architecture documentation](docs/architecture.html).

```mermaid
flowchart LR
    Browser --> Flask[Flask Routes and Validation]
    Flask --> Auth[Session and Role Authorization]
    Auth --> SQLAlchemy
    SQLAlchemy --> SQLite
    SQLite --> Services[Pandas and Chart Processing]
    Services --> Response[Jinja Page or CSV Response]
```

## 6. Processing Pipeline

The implemented pipeline is:

1. Browser input is submitted through login, forms, filters, or CSV upload.
2. Flask validates CSRF, session state, role permission, values, and dates.
3. SQLAlchemy executes scoped reads or writes.
4. SQLite stores/retrieves application records.
5. Analytics or chart services calculate summaries.
6. Flask returns Jinja HTML, a redirect/flash message, notification state, or CSV content.

CSV import/export is implemented. There is no independent REST processing pipeline and no external API pipeline.

## 7. Course Topics Mapping

| Course topic | PalayTrack implementation |
|---|---|
| Web application frameworks | Flask application factory and blueprints |
| Database systems | SQLAlchemy models and SQLite |
| Authentication | Flask-Login and Werkzeug password hashing |
| Authorization | Role decorators and Farm Owner scope checks |
| Input validation | CSRF, route validation, date/value checks, CSV validation |
| Data analysis | Pandas analytics summaries |
| Data visualization | Matplotlib charts |
| Software testing | pytest and isolated in-memory SQLite fixtures |
| Security | CSRF, secure session settings, role checks, security headers |
| Responsive UI | Jinja, shared CSS, mobile navigation and tables |
| Documentation | README, architecture, AI-Slop evidence, test records |

## 8. REST API Documentation

**Status: Not implemented.**

PalayTrack does not expose documented REST or JSON API endpoints and has no OpenAPI/Swagger specification. Existing routes return HTML pages, redirects, or CSV downloads.

Example browser routes:

- `/login`
- `/`
- `/farmers/`
- `/farms/`
- `/seasons/`
- `/records/`
- `/analytics/`
- `/notifications/`
- `/architecture`
- `/settings/personal`
- `/settings/users`
- `/settings/system`

CSRF-protected browser mutations do not constitute REST API endpoints.

## 9. External API Integration

**Status: Inactive / not implemented.**

No external HTTP API client, external identity provider, payment provider, webhook, or external service is integrated. No external API key or live external endpoint is required.

## 10. Installation and Running Instructions

Requirements:
- Python 3.10 or later
- Windows PowerShell or an equivalent Python environment

```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
python run.py
```

Copy the generated random value into `.env` as `SECRET_KEY`.

The development server uses `127.0.0.1:5001` unless `PORT` is set. Do not use demo seeding against a database containing real records.

Create an initial administrator interactively:

```powershell
python -m flask --app run:app create-admin
```

## 11. Environment Variables

| Variable | Required | Verified purpose |
|---|---|---|
| `SECRET_KEY` | Production | Flask session signing key; production requires at least 32 characters |
| `ENVIRONMENT` | Recommended | `development` or `production`; defaults to `development` |
| `DATABASE_URL` | Optional | SQLAlchemy database URL; local SQLite is the default |
| `PORT` | Optional | Server port; defaults to `5001` for `python run.py` |

`.env.example` contains safe placeholders only. Never commit `.env` or real secrets.

Example local SQLite configuration:

```text
ENVIRONMENT=development
DATABASE_URL=sqlite:///instance/rice_farm.db
```

## 12. Database Schema, ERD, Seed Data, and Roles

Local storage uses SQLite through SQLAlchemy.

Implemented models/tables:

- `user`
- `farmer`
- `farm`
- `season`
- `farm_record`
- `input_cost`
- `notification`
- `user_preference`
- `system_setting`

Primary relationships:

- A farmer may have multiple farms.
- A farm may have multiple farm records.
- A season may have multiple farm records.
- A farm record may have multiple input costs.
- A user may link to a farm owner profile.
- A user may have one user preference.

```mermaid
erDiagram
    USER ||--o| USER_PREFERENCE : has
    USER }o--o| FARMER : links
    FARMER ||--o{ FARM : owns
    FARM ||--o{ FARM_RECORD : contains
    SEASON ||--o{ FARM_RECORD : includes
    FARM_RECORD ||--o{ INPUT_COST : has
```

`seed_demo.py` contains fictional demonstration records. It must not be run against production data.

Roles:

- Administrator
- Staff
- Farm Owner

## 13. Testing and Test Coverage

Run the complete test suite:

```powershell
python -m pytest -q tests
```

Actual verified result: **31 passed, 3 warnings**.

The three warnings are SQLAlchemy deprecation warnings for legacy `Query.get()` usage. The suite uses isolated in-memory SQLite through `tests/conftest.py`.

Coverage tooling and a verified percentage are not currently configured. Do not claim a coverage percentage.

Tests cover login, CSRF, role access, dashboard/routes, Architecture access, analytics, harvest workflows, cost validation, logout, seasons, and related behavior.

## 14. Deployment

**Status: Not deployed yet.**

The repository and application are prepared locally, but no public URL has been verified. Deployment must not use an ephemeral SQLite filesystem.

The previously discussed Render architecture is not active. It requires separate explicit approval and a verified persistent database before migration or deployment.

Deployment remains to be verified with:
- Render Web Service or an approved free-only alternative
- Render Free PostgreSQL or another explicitly approved service
- SQLAlchemy/PostgreSQL compatibility
- Secure environment variables
- Public URL verification
- Database persistence verification

No database migration or deployment has occurred.

## 15. AI Slop vs. Engineered Comparison

**Authentic AI-Slop status:** No verifiable original AI-Slop source, screenshots, prompts, commits, or historical test results are available.

The older project backup is an older functional baseline, not evidence of AI-generated or unreviewed origin.

- [Comparison document](docs/ai_slop_comparison.md)
- [Evidence notes](docs/evidence/ai-slop-vs-engineered/evidence-notes.md)
- [Test comparison](docs/evidence/ai-slop-vs-engineered/test-comparison.md)
- [Architecture evidence section](app/templates/architecture.html)

Genuine current-engineered screenshots use isolated fictional demonstration data. No reconstruction or historical claim is fabricated.

## 16. AI Tools Disclosure

AI-assisted development tools were used for code review, documentation, and implementation support. Final source changes were inspected and the project test suite was run with its existing environment.

No AI tool is represented as the original author of a historical AI-Slop version. AI-Slop provenance remains unverified.

## 17. Contributors

- Repository owner: [mangunayliezelle18-cmd](https://github.com/mangunayliezelle18-cmd)
- Project maintainer/contributor information for additional named people is not yet verified and is therefore not fabricated.
