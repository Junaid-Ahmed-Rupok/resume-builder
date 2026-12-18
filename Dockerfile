# One image for laptop and server. Works on x86 (your laptop, Google Cloud) and
# Arm (Oracle Ampere A1): the Tailwind binary is picked by CPU type.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# WeasyPrint needs Pango (text layout, Bangla shaping through HarfBuzz)
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fontconfig curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# pg_dump/pg_restore 17 (must be at least the server's version: Neon and local both run 17)
RUN install -d /usr/share/postgresql-common/pgdg \
 && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
 && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update && apt-get install -y --no-install-recommends postgresql-client-17 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ARG REQS=requirements.txt
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r ${REQS}

# Standalone Tailwind CLI: no Node.js, no npm
ARG TAILWIND_VERSION=v4.3.3
ARG TARGETARCH
RUN case "${TARGETARCH}" in arm64) T=linux-arm64 ;; *) T=linux-x64 ;; esac \
 && curl -fsSL -o /usr/local/bin/tailwindcss "https://github.com/tailwindlabs/tailwindcss/releases/download/${TAILWIND_VERSION}/tailwindcss-${T}" \
 && chmod +x /usr/local/bin/tailwindcss

COPY . .
RUN tailwindcss -i static/src/input.css -o static/css/app.css --minify \
 && DJANGO_SECRET_KEY=build-only-not-secret python manage.py collectstatic --noinput --ignore src
# (--ignore src: the Tailwind source file isn't served, and WhiteNoise can't process its @import)

RUN useradd --create-home app && mkdir -p /data && chown -R app /data /app
USER app

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60", "--access-logfile", "-"]
