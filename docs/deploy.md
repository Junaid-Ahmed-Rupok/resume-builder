# Going live (Step 12) and moving hosts

Check every free-tier limit on the provider's current official page before you rely on it: these change.

## 0. What you need first (you do these sign-ups yourself)

| Account | What for | Free plan to pick |
|---|---|---|
| Oracle Cloud | The server (Ampere A1 Arm, "Always Free") | Always Free shape VM.Standard.A1.Flex |
| Neon | PostgreSQL database | Free |
| Cloudflare | Domain DNS (Domain Name System), HTTPS, caching, R2 storage | Free; R2 free tier |
| A domain registrar | Your domain (~$10 a year) | Any; Cloudflare Registrar sells at cost |
| Sentry | Error alerts | Developer (free) |
| UptimeRobot | Downtime alerts | Free |

Keys and passwords go only into the server's `~/seamline/.env`, never into chat or Git.

## 1. Create the server (Oracle Cloud)

1. Compute > Instances > Create instance. Image: Canonical Ubuntu 24.04. Shape: Ampere, VM.Standard.A1.Flex,
   2 OCPU (Oracle CPU) and 12 GB memory (stays inside Always Free; check the current limit).
2. Add your SSH (Secure Shell) public key. On Windows: `ssh-keygen -t ed25519`, then paste the contents of
   `C:\Users\<you>\.ssh\id_ed25519.pub`.
3. If you see "Out of host capacity", try another availability domain, or try again later. It can take days.
4. In the instance's subnet > Security List, add ingress rules for TCP 80 and 443 from 0.0.0.0/0.
5. Set a billing alert: Billing > Budgets > Create budget, amount 1 USD, alert at 1%.

## 2. Set up the server

```bash
ssh ubuntu@<server-ip>
git clone https://github.com/Junaid-Ahmed-Rupok/<repo>.git seamline   # private repo: use a GitHub deploy key
cd seamline
bash deploy/setup-server.sh
exit                       # log out and back in so Docker works without sudo
```

## 3. Database (Neon) and files (R2)

1. Neon: create a project in the region closest to the server. Copy the connection string (pooled) into `.env`
   as `DATABASE_URL`. Add `?sslmode=require` if it isn't there.
2. Cloudflare R2: create two private buckets, `seamline-files` and `seamline-backups`. Create an API token with
   "Object Read & Write" on just those two buckets. Put the account ID, key ID and secret in `.env`.

## 4. The `.env` on the server

Start from `.env.example` and change these:

```
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<run: python3 -c "import secrets; print(secrets.token_urlsafe(50))">
DJANGO_ALLOWED_HOSTS=example.com,www.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://example.com,https://www.example.com
DATABASE_URL=<from Neon>
HUEY_IMMEDIATE=False
RATELIMIT_IP_META_KEY=HTTP_CF_CONNECTING_IP
SITE_DOMAIN=example.com
R2_ACCOUNT_ID=... R2_ACCESS_KEY_ID=... R2_SECRET_ACCESS_KEY=...
R2_MEDIA_BUCKET=seamline-files
R2_BACKUP_BUCKET=seamline-backups
BACKUPS_ENABLED=True
BACKUP_KEY=<run: docker compose -f deploy/docker-compose.prod.yml run --rm web python manage.py backup_db --new-key>
SENTRY_DSN=<from Sentry>
EMAIL_BACKEND=<your email provider's SMTP settings, then ACCOUNT_EMAIL_VERIFICATION=mandatory>
```

Write `BACKUP_KEY` down offline too. Without it, no backup can be opened.

## 5. Start the app

```bash
cd ~/seamline
docker compose -f deploy/docker-compose.prod.yml up -d --build
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py migrate
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py createsuperuser
curl -s http://127.0.0.1:8000/healthz      # {"ok": true}
```

## 6. Domain, HTTPS and Nginx (Cloudflare)

1. Add your domain to Cloudflare and change the nameservers at your registrar to Cloudflare's.
2. DNS: an `A` record for `@` and for `www` pointing to the server IP, proxied (orange cloud).
3. SSL/TLS > Overview: mode **Full (strict)**. SSL/TLS > Origin Server > Create certificate (15 years).
   On the server save the certificate as `/etc/ssl/cloudflare/origin.pem` and the key as
   `/etc/ssl/cloudflare/origin.key` (`sudo nano`, then `sudo chmod 600 /etc/ssl/cloudflare/origin.key`).
4. Nginx:
   ```bash
   sudo cp deploy/nginx/seamline.conf /etc/nginx/sites-available/seamline
   sudo sed -i 's/example.com/YOURDOMAIN/g' /etc/nginx/sites-available/seamline
   sudo ln -s /etc/nginx/sites-available/seamline /etc/nginx/sites-enabled/
   sudo rm -f /etc/nginx/sites-enabled/default
   sudo nginx -t && sudo systemctl reload nginx
   ```
5. Open https://YOURDOMAIN. Then Search Console and Bing Webmaster Tools: add the site and submit
   `https://YOURDOMAIN/sitemap.xml`.

## 7. Measure (do not skip)

```bash
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py measure
free -h
```

From your laptop (PowerShell): `curl.exe -o NUL -s -w "%{time_total}\n" https://YOURDOMAIN/` five times.
Targets: landing page under 2 s on mobile data, preview under 300 ms, PDF under 10 s. If PDFs push memory
too high, keep `PDF_WORKERS=1`.

## 8. Monitoring (Step 13)

- Sentry: create a Django project, copy its DSN (Data Source Name) into `.env`, restart. Nothing people
  type (resumes, job posts) is sent: the app strips request data first.
- UptimeRobot: an HTTP(S) monitor on `https://YOURDOMAIN/healthz` every 5 minutes, with email alerts.
  This is a monitor, not a keep-awake ping: Neon still sleeps between real visits.

## 9. Backups (Step 13)

The worker makes an encrypted backup every night at 3 AM Dhaka time (7 daily and 4 weekly copies kept).

```bash
# make one now and check it appears in the R2 bucket
docker compose -f deploy/docker-compose.prod.yml exec worker python manage.py backup_db
```

**Monthly restore test** (first Monday of each month): in Neon, create a branch called `restore-test`, copy its
connection string, then:

```bash
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py restore_backup latest --target-url "<restore-test URL>"
```

Point a local copy of the site at that URL, check that users and documents are there, then delete the branch.

## 10. Updating the site

```bash
cd ~/seamline && git pull
docker compose -f deploy/docker-compose.prod.yml up -d --build
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py migrate
```

For changes that take a while, set `MAINTENANCE_MODE=True` in `.env` and restart first, then set it back.

## Moving to another host in under 2 hours

Everything that matters lives outside the server: the database is on Neon, files and backups are on R2, the
code is on GitHub and DNS is on Cloudflare. A move is just a new machine.

| Time | Step |
|---|---|
| 0:00 | Set `MAINTENANCE_MODE=True` on the old server and restart (visitors see the maintenance page). |
| 0:05 | Run `backup_db` once more so the latest data is safe. |
| 0:10 | Create the new server (any Ubuntu 24.04 VM, Arm or x86). Run `deploy/setup-server.sh`. |
| 0:40 | Clone the repo, copy `.env` from the old server (`scp`), start the app, run `migrate`. |
| 1:00 | Copy the Cloudflare origin certificate and the Nginx config. Test with `curl -k https://<new-ip> -H "Host: YOURDOMAIN"`. |
| 1:15 | In Cloudflare DNS, point `@` and `www` at the new IP (proxied, so it takes effect in seconds). |
| 1:20 | Set `MAINTENANCE_MODE=False` on the new server, check sign-in, preview, a PDF and `/healthz`. |
| 1:30 | Turn off the old server. Update the UptimeRobot monitor if the address changed. |

If the database also has to move (leaving Neon): `restore_backup latest --target-url <new database URL>`, then
change `DATABASE_URL`. Add 30 minutes.
