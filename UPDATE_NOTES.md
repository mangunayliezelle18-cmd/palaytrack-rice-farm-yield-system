# PalayTrack Complete Submission Package — Update Notes

## Included changes

- Reworked the first Architecture diagram as a five-component landscape system flow with a horizontal-scroll fallback on narrow screens.
- Added the “AI Slop vs. Engineered” comparison section, based on the earlier source archive and current project implementation. The provenance note clearly identifies the label as the project owner's presentation designation, not independently verified authorship.
- Added six actual screenshots supplied by the project owner: earlier Login/Dashboard/Analytics and current Login/Dashboard/Analytics.
- Excluded the Current Rice Fields screenshot as requested. Rice Field Management remains documented as a feature.
- Updated README feature, architecture, screenshots, database-preservation, and local setup information.
- Added database restore and Git/Render release instructions.
- Preserved the compatibility labels `Actual Processing Pipeline` and `Export CSV` while retaining the export-format selector.

## Intentionally not included

- No SQLite database (`instance/rice_farm.db`). The project owner's existing database must be restored locally or maintained in the hosted database service; it is not committed to Git.
- No `.env`, private credentials, `.git` directory, or virtual environment.
- No Current Rice Fields screenshot.

## Source basis

This package was built from the full PalayTrack source package whose core files and latest architecture/analytics files matched the SHA-256 hashes previously verified by the project owner. The included code is the complete source project, not a patch-only package.
