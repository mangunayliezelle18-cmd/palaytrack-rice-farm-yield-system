# PalayTrack AI Slop vs. Engineered Evidence Notes

**Evidence status: PARTIAL**

No authentic AI-Slop implementation, original AI-Slop screenshot, or historical AI-Slop test log was found. The older backup was not AI-generated and is not presented as such.

## What was inspected

- Active PalayTrack project folder
- Existing older functional baseline folder
- Git repository state and branches
- Existing documentation and screenshots
- Flask routes, Jinja templates, static assets, models, services, tests, and configuration
- The isolated test suite and running engineered application

No production database, account, password hash, or personal/production record was used to capture screenshots.

## Engineered screenshots captured

The engineered instance was run on `http://127.0.0.1:5010` against a temporary SQLite file in the Copilot session folder. It was populated with the project's existing fictional demonstration seed data and an isolated `evidence-admin` account. The account and database were used only for browser evidence and are not production credentials.

Browser device emulation was reset before capture. The desktop emulation reported `innerWidth: 1366`, `innerHeight: 768`, and devicePixelRatio approximately 1. The mobile emulation reported `innerWidth: 390`, `innerHeight: 844`, and devicePixelRatio approximately 1.

| File | Page | Viewport |
|---|---|---|
| `engineered/dashboard-desktop-1366x768.png` | Dashboard | 1366 × 768 |
| `engineered/dashboard-mobile-390x844.png` | Dashboard | 390 × 844 |
| `engineered/harvest-records-desktop-1366x768.png` | Harvest Records | 1366 × 768 |
| `engineered/harvest-records-mobile-390x844.png` | Harvest Records | 390 × 844 |

Screenshots are full-page captures of the actual running Flask application. No fabricated browser frame, cursor, timestamp, watermark, or decorative element was added.

## AI-Slop evidence

No files or folders were placed in `ai-slop/` because there is no verifiable original to preserve. No reconstruction was labeled as authentic. The `ai-slop/` and `comparison/` folders are omitted unless separately supplied historical evidence becomes available.

## Tests actually run

Command:

```text
python -m pytest -q tests
```

Result: **31 passed, 3 warnings**.

- Three warnings are SQLAlchemy legacy `Query.get()` deprecation warnings.
- Tests use in-memory SQLite through `tests/conftest.py`.
- The production database was not used or modified.

No authentic Slop test suite exists. Therefore, no AI-Slop test pass/fail result is claimed.

## Limitations

- No original AI-Slop source, prompt, branch, commit, screenshot, or test report was found.
- No automated accessibility audit or performance benchmark was run.
- No baseline accessibility, responsiveness, or performance evidence is available.
- A future comparison must use a provenance-confirmed Slop version and matching viewport/page pairs.
