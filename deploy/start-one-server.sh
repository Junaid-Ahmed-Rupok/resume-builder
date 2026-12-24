#!/usr/bin/env bash
# Everything in one free container: update the database, make your admin login, serve the site.
set -e
python manage.py migrate --noinput
python manage.py ensure_owner
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 4 --timeout 120 --access-logfile -
