# Restore an Existing PalayTrack SQLite Database

This source package intentionally excludes `instance/rice_farm.db`, `.env`, and virtual environments. If you are updating an existing local installation, use a verified backup of its database. Do not use a blank/new database if you need the existing account and farm records.

## Windows PowerShell

1. Stop the Flask server with `Ctrl+C`.
2. Extract this project to a new folder.
3. Copy the original database from your verified working project only after confirming that it is the correct database and that the model/configuration files are compatible.
4. In PowerShell, from the extracted project's root, run:

```powershell
$source = "$env:USERPROFILE\Downloads\PalayTrack-Final Updated\instance\rice_farm.db"
$target = ".\instance\rice_farm.db"

if (!(Test-Path $source)) { throw "Source database not found." }
if (Test-Path $target) { throw "Target exists; stop and inspect it before replacing." }
New-Item -ItemType Directory -Path ".\instance" -Force | Out-Null
Copy-Item $source $target
```

Change `$source` to the verified location of your own database. The example path is specific to one prior local setup and may not exist on another computer.

5. Verify that the expected tables and records are present before starting Flask.
6. Keep a separate backup. Do not commit the `.db` file to Git.

## Render / hosted deployment

Do not deploy the local SQLite database by committing it to Git. Keep the hosted database configured through the private `DATABASE_URL` environment variable. Confirm database persistence and backups in the hosting provider dashboard before deploying application changes.
