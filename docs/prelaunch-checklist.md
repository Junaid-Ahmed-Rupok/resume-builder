# Pre-launch checklist (Step 15)

Tick every line on the real server before taking any payment, even in beta.

## Settings
- [ ] `DJANGO_DEBUG=False` and a long random `DJANGO_SECRET_KEY` (never the example value).
- [ ] `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` list only your domain.
- [ ] `python manage.py check --deploy` shows only the two HSTS (HTTP Strict Transport Security)
      subdomain/preload warnings, which stay off until every subdomain uses HTTPS.
- [ ] `.env` is not in Git: `git ls-files | findstr .env` shows only `.env.example`.
- [ ] `PREMIUM_FOR_EVERYONE` is absent or False. `PAYMENTS_OPEN=False` until the payment sandbox test passes.

## HTTPS and cookies
- [ ] http:// redirects to https:// (Cloudflare "Always Use HTTPS" on, SSL mode Full (strict)).
- [ ] Cookies show Secure and HttpOnly in the browser's developer tools (Application > Cookies).

## Limits (built in; check they work on the live site)
- [ ] Sign-in: 6 wrong passwords in 5 minutes shows a "too many attempts" message.
- [ ] Pasting a 25,000-character job post shows the length message, not an error page.
- [ ] Uploading a BibTeX file over 500 KB is refused with a clear message.
- [ ] Hitting the live preview very fast eventually shows the "slow down" message (rate limit).
- [ ] `RATELIMIT_IP_META_KEY=HTTP_CF_CONNECTING_IP`, so limits use the visitor's real address.

## Data
- [ ] `backup_db` ran and a file appears in the R2 backup bucket.
- [ ] A restore into a Neon test branch worked (docs/deploy.md, section 9).
- [ ] `BACKUP_KEY` is written down offline.
- [ ] Deleting a test account removes its documents and PDFs.

## Pages
- [ ] Privacy and Terms: your legal name, contact email and the date are filled in (`.env`: `LEGAL_NAME`,
      `CONTACT_EMAIL`, `LEGAL_UPDATED`), and you have read both pages in full.
- [ ] Why us: re-check every Zety and Resume.io fact on their current sites and update the "checked on" date.
- [ ] Maintenance mode: set `MAINTENANCE_MODE=True`, restart, see the 503 page in a private window, set it back.

## Monitoring
- [ ] Sentry receives a test error: `docker compose -f deploy/docker-compose.prod.yml exec web python -c "import sentry_sdk, django; django.setup(); sentry_sdk.capture_message('test')"`
      (run with `DJANGO_SETTINGS_MODULE=config.settings`).
- [ ] UptimeRobot monitor on `/healthz` is green and sends you email.

## Payments (docs/first-sale.md)
- [ ] bKash: pay yourself ৳99 from another number, send the TrxID, approve it in the admin, see Premium turn on.
- [ ] Polar: in Polar's sandbox, a test purchase unlocks Premium at once and a refund takes it back.
- [ ] Sending the same webhook twice changes nothing the second time.
- [ ] A webhook with a wrong signature is refused.
