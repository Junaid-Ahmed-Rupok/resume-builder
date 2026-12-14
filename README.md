# Seamline (working name): resume and CV builder

Django 5.2 LTS (long-term support), PostgreSQL, HTMX, Tailwind CSS (standalone CLI, no Node.js),
WeasyPrint for PDFs, Huey for background jobs. Runs in Docker.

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

## Going live and running it

- `docs/deploy.md`: server setup (Oracle Cloud), Neon, Cloudflare R2, HTTPS, measurements, monitoring,
  backups and the plan for moving hosts in under 2 hours.
- `docs/prelaunch-checklist.md`: everything to tick before taking payments.
- `deploy/`: production Docker Compose file, Nginx config, one-time server setup script.
- `python manage.py backup_db` / `restore_backup latest --target-url ...` / `measure`.

## Before every push

Run `git log -3` and check that every commit shows only your own name and has no
"Co-Authored-By" line.
