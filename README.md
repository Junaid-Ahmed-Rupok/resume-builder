# Seamline (working name): resume and CV builder

Django 5.2 LTS (long-term support), PostgreSQL, HTMX, Tailwind CSS (standalone CLI, no Node.js),
WeasyPrint for PDFs, Huey for background jobs. Runs in Docker.

## What the PDFs look like

These are real exports from the app's PDF engine (WeasyPrint), made from the built-in sample resumes by `acceptance/run_acceptance.py`.

![Six resume templates: Modern, Classic and Minimal in English, Bangladesh and Modern in Bangla, and the academic CV](docs/screenshots/templates-gallery.png)

Top row: Modern, Classic and Minimal. Bottom row: the Bangladesh template, Modern in Bangla, and page 1 of a 4-page academic CV.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/template-modern-en.png" alt="Modern template, full page"></td>
<td width="50%"><img src="docs/screenshots/template-academic-1.png" alt="Academic CV, first page"></td>
</tr>
<tr>
<td align="center">Modern template (free)</td>
<td align="center">Academic CV, page 1</td>
</tr>
</table>

To add pictures of the site's own pages, run the site and then `python scripts/take_screenshots.py`. It saves them to `docs/screenshots/site-*.png`.

## Start (Windows, see the Step 2 guide for the full walkthrough)

```powershell
copy .env.example .env          # then set DJANGO_SECRET_KEY in .env
tools\tailwindcss.exe -i static/src/input.css -o static/css/app.css --watch   # own window
docker compose up --build
docker compose exec web python manage.py migrate
```

Open http://localhost:8000.

## Checks

```powershell
docker compose exec web pytest                              # unit tests
# or without Docker: pip install -r requirements.txt -r requirements-dev.txt, then pytest
docker compose exec web python acceptance/run_acceptance.py # PDF template acceptance test
docker compose exec web python manage.py render_mockups     # design mockups -> mockups/dist/
python scripts/check_contrast.py                            # colour contrast
```

## Layout

- `config/` settings and URLs. All secrets come from environment variables; `.env` is never committed.
- `apps/core/` home page, health check, maintenance mode, `{% icon %}` tag, mockup renderer.
- `apps/tailoring/engine.py` interface for `analyze_jd`, `score_match`, `suggest_bullet_edits` (built in Step 4).
- `apps/exports/` PDF rendering (`pdf.py`), background task (`tasks.py`), sample documents.
- `templates/documents/` the five document templates (Modern, Classic, Minimal, Bangladesh, Academic).
- `templates/mockups/` the Step 3 screen designs.
- `static/` Tailwind source, print CSS, fonts, icons, vendored Alpine.js and htmx.
- `docs/design-system.md` colours, contrast results, type, components.

## Android app

`android/` holds the Android app. GitHub builds the APK and puts it on the **Releases** page
(workflow `.github/workflows/android.yml`). See `android/README.md` for installing it, choosing the
website it opens, and the signing key.

## Going live and running it

- `docs/deploy.md`: server setup (Oracle Cloud), Neon, Cloudflare R2, HTTPS, measurements, monitoring,
  backups and the plan for moving hosts in under 2 hours.
- `docs/prelaunch-checklist.md`: everything to tick before taking payments.
- `deploy/`: production Docker Compose file, Nginx config, one-time server setup script.
- `python manage.py backup_db` / `restore_backup latest --target-url ...` / `measure`.

## Before every push

Run `git log -3` and check that every commit shows only your own name and has no
"Co-Authored-By" line.
