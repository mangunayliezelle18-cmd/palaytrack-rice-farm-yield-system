# Git and Render Release Checklist

Use the existing Git clone connected to the Render service's deployment branch. Do not initialize a separate repository if the project already has a `.git` directory.

1. Back up the existing local database and confirm that `.env`, `instance/`, and virtual environments are excluded by `.gitignore`.
2. Copy the updated source files into the existing Git working tree; do not commit a local database or credentials.
3. Run `python -m pytest -v` from the project's activated virtual environment. Record the actual result.
4. Review the changed files with `git status --short` and `git diff --check`.
5. Stage only intended source/documentation changes, review `git diff --cached --stat`, then commit and push to the Render-connected branch.
6. Check the Render deployment log. Confirm the build succeeds, then manually verify the live login, role-specific views, Analytics, Import/Export, and Architecture page.

Example commands (run only from the correct existing Git clone):

```powershell
git status --short
git diff --check
python -m pytest -v
git add README.md app docs pipeline tests requirements.txt Procfile run.py
git diff --cached --stat
git commit -m "Update PalayTrack system, architecture and evidence"
git push origin main
```

Review `git status` before staging. Do not use `git add .` until you have checked that no database, `.env`, backup, or unrelated files are included. A successful push triggers deployment only if the Render service is configured to auto-deploy from that repository and branch.
