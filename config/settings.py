"""Settings for the resume/CV builder.

Every secret and every value that differs between laptop and server comes from
environment variables (a local `.env` file in development). Nothing secret is
written in this file.
"""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

DEBUG = env.bool("DJANGO_DEBUG", default=False)
SECRET_KEY = env("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
# Render.com sets this to the site's own address (your-app.onrender.com).
if _render_host := env("RENDER_EXTERNAL_HOSTNAME", default=""):
    ALLOWED_HOSTS.append(_render_host)
    CSRF_TRUSTED_ORIGINS.append(f"https://{_render_host}")
SITE_NAME = env("SITE_NAME", default="Seamline")
# Shown on the privacy and terms pages. Use an address you check; never a personal phone number.
CONTACT_EMAIL = env("CONTACT_EMAIL", default="hello@example.com")
LEGAL_NAME = env("LEGAL_NAME", default="[Your full legal name]")
HOSTING_NAME = env("HOSTING_NAME", default="Oracle Cloud")  # named on the privacy page; must be true
LEGAL_UPDATED = env("LEGAL_UPDATED", default="[date you publish]")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    "django.contrib.sitemaps",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "django_htmx",
    "huey.contrib.djhuey",
    "apps.core",
    "apps.tailoring",
    "apps.exports",
    "apps.documents",
    "apps.jobs",
    "apps.scholar",
    "apps.billing",
]

MIDDLEWARE = [
    "apps.core.middleware.LiveCheckMiddleware",
    "apps.core.middleware.ForwardedAddressMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "apps.core.middleware.MaintenanceModeMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.site",
            ],
        },
    },
]

DATABASES = {"default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Bangla-first: both languages from day one
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("bn", "বাংলা")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not DEBUG
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# ----- Cloudflare R2 (S3-compatible). One account, two private buckets: files and backups. -----
R2_ACCOUNT_ID = env("R2_ACCOUNT_ID", default="")
R2_ACCESS_KEY_ID = env("R2_ACCESS_KEY_ID", default="")
R2_SECRET_ACCESS_KEY = env("R2_SECRET_ACCESS_KEY", default="")
R2_MEDIA_BUCKET = env("R2_MEDIA_BUCKET", default="")     # finished PDFs (deleted after EXPORT_KEEP_MINUTES)
R2_BACKUP_BUCKET = env("R2_BACKUP_BUCKET", default="")   # encrypted database backups
if R2_MEDIA_BUCKET:
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": {
        "bucket_name": R2_MEDIA_BUCKET,
        "endpoint_url": f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
        "access_key": R2_ACCESS_KEY_ID, "secret_key": R2_SECRET_ACCESS_KEY,
        "region_name": "auto", "default_acl": None, "querystring_auth": True, "file_overwrite": False,
    }}

# ----- Backups (Step 13): nightly encrypted pg_dump to R2_BACKUP_BUCKET -----
BACKUPS_ENABLED = env.bool("BACKUPS_ENABLED", default=False)
BACKUP_KEY = env("BACKUP_KEY", default="")
BACKUP_KEEP_DAILY = env.int("BACKUP_KEEP_DAILY", default=7)
BACKUP_KEEP_WEEKLY = env.int("BACKUP_KEEP_WEEKLY", default=4)

# Finished PDFs live here briefly when R2_MEDIA_BUCKET is empty (local disk).
MEDIA_ROOT = Path(env("MEDIA_ROOT", default=str(BASE_DIR / "data" / "media")))
MEDIA_URL = "/media/"  # never served directly: downloads go through a view that checks ownership
EXPORT_KEEP_MINUTES = env.int("EXPORT_KEEP_MINUTES", default=60)

# Rate-limit counters. Local memory is per process: with 2 Gunicorn workers the
# real limit is up to 2x the setting, which is fine at our size. No Redis needed.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "resume"}}
RATELIMIT_USE_CACHE = "default"
# Behind Cloudflare + Nginx in production, set this to HTTP_CF_CONNECTING_IP (Step 12).
TRUST_FORWARDED_FOR = env.bool("TRUST_FORWARDED_FOR", default=False)  # Render: True
RATELIMIT_IP_META_KEY = env("RATELIMIT_IP_META_KEY", default="REMOTE_ADDR")

# Background queue: SQLite-backed Huey, so no Redis and no polling of Neon
# (polling would keep Neon awake and use up its free compute hours).
HUEY_DB_PATH = Path(env("HUEY_DB_PATH", default=str(BASE_DIR / "data" / "huey.sqlite3")))
HUEY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)  # a fresh clone has no data/ folder yet
HUEY = {
    "huey_class": "huey.SqliteHuey",
    "name": "resume",
    "filename": str(HUEY_DB_PATH),
    "immediate": env.bool("HUEY_IMMEDIATE", default=False),
    "consumer": {"workers": env.int("PDF_WORKERS", default=1), "worker_type": "thread"},
}

# Product limits (tuned after measuring on the real server)
RATELIMIT_ANON_SESSION = env("RATELIMIT_ANON_SESSION", default="60/m")
RATELIMIT_ANON_IP = env("RATELIMIT_ANON_IP", default="300/m")
RATELIMIT_USER = env("RATELIMIT_USER", default="120/m")
MAX_JD_CHARS = env.int("MAX_JD_CHARS", default=20000)
MAX_BIBTEX_BYTES = env.int("MAX_BIBTEX_BYTES", default=500_000)
MAX_DOC_BYTES = env.int("MAX_DOC_BYTES", default=300_000)  # one posted resume or CV as JSON
RATELIMIT_EXPORT = env("RATELIMIT_EXPORT", default="20/h")  # PDF exports per browser or user
RATELIMIT_IMPORT = env.str("RATELIMIT_IMPORT", default="10/m")
MAX_RESUME_FILE_BYTES = env.int("MAX_RESUME_FILE_BYTES", default=4_000_000)  # an old resume to bring in
RATELIMIT_TAILOR = env("RATELIMIT_TAILOR", default="20/m")  # job-post analyses per browser or user
DATA_UPLOAD_MAX_MEMORY_SIZE = 1_000_000

# ----- Payments (docs/first-sale.md). The master switch, then one block per way to pay. -----
PAYMENTS_OPEN = env.bool("PAYMENTS_OPEN", default=False)
# bKash, for Bangladesh. The buyer pays this number and types the TrxID; you approve it in the admin.
BKASH_NUMBER = env("BKASH_NUMBER", default="")
BKASH_ACTION = env("BKASH_ACTION", default="Payment")  # what the buyer taps in the bKash app: Payment or Send Money
BKASH_PROVISIONAL_HOURS = env.int("BKASH_PROVISIONAL_HOURS", default=24)  # Premium while you check; 0 = off
# Polar, for cards everywhere else. Each value is "checkout link|product id".
POLAR_WEBHOOK_SECRET = env("POLAR_WEBHOOK_SECRET", default="")
POLAR_PRODUCTS = {}
for _region in ("high", "low"):
    for _plan in ("month", "year"):
        _link, _, _pid = env(f"POLAR_{_region}_{_plan}".upper(), default="").partition("|")
        if _link.strip().startswith("https://") and _pid.strip():
            POLAR_PRODUCTS[(_region, _plan)] = (_link.strip(), _pid.strip())
# Where to tell you about a new payment. Both are optional; use at least one.
OWNER_EMAIL = env("OWNER_EMAIL", default="")
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", default="")
TELEGRAM_CHAT_ID = env("TELEGRAM_CHAT_ID", default="")
MAINTENANCE_MODE = env.bool("MAINTENANCE_MODE", default=False)
# Local testing only: treat every signed-in account as Premium. Ignored unless DEBUG is on.
PREMIUM_FOR_EVERYONE = DEBUG and env.bool("PREMIUM_FOR_EVERYONE", default=False)

# Production hardening, active whenever DEBUG is False
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600)  # raise to 31536000 after launch
    # Turn these on only once every subdomain serves HTTPS (check --deploy warns until then; that's expected).
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False)
    SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}

# ----- Error tracking (Sentry free plan). Empty DSN = off. -----
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk

    def _scrub(event, _hint):
        # Never send what people typed: resumes, job posts, BibTeX, cookies.
        req = event.get("request") or {}
        for k in ("data", "cookies", "query_string"):
            req.pop(k, None)
        (req.get("headers") or {}).pop("Cookie", None)
        return event

    sentry_sdk.init(dsn=SENTRY_DSN, send_default_pii=False, traces_sample_rate=0.0,
                    environment=env("SENTRY_ENVIRONMENT", default="production"), before_send=_scrub)

# Django 6 default: a link typed without a scheme is treated as https.
FORMS_URLFIELD_ASSUME_HTTPS = True

# ORCID public API results are cached this long (seconds).
ORCID_CACHE_SECONDS = env.int("ORCID_CACHE_SECONDS", default=86400)

# ----- Accounts (django-allauth): email + Google. Sign-up is only needed to save to the cloud. -----
SITE_ID = 1
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_UNIQUE_EMAIL = True
# "optional" lets people in at once; switch to "mandatory" once real email sending works (Step 12).
ACCOUNT_EMAIL_VERIFICATION = env("ACCOUNT_EMAIL_VERIFICATION", default="optional")
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True
ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = False
ACCOUNT_SESSION_REMEMBER = None  # shows a "Remember me" box
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "http" if DEBUG else "https"
ACCOUNT_RATE_LIMITS = {
    "login_failed": "5/5m/ip,5/5m/key",
    "signup": "10/h/ip",
    "reset_password": "5/h/ip,3/h/key",
    "confirm_email": "1/3m/key",
}
ACCOUNT_ADAPTER = "apps.core.accounts.AccountAdapter"
SOCIALACCOUNT_LOGIN_ON_GET = False  # a button press, never a bare link, starts Google sign-in
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SOCIALACCOUNT_STORE_TOKENS = False
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": ["openid", "email", "profile"],
        "AUTH_PARAMS": {"prompt": "select_account"},
        "EMAIL_AUTHENTICATION": True,
        # Keys come only from your .env file. With no keys, the Google button is hidden.
        "APPS": [{"client_id": env("GOOGLE_CLIENT_ID"), "secret": env("GOOGLE_CLIENT_SECRET"), "key": ""}]
        if env("GOOGLE_CLIENT_ID", default="") else [],
    }
}
LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "dashboard"
ACCOUNT_LOGOUT_REDIRECT_URL = "home"

# Email: printed to the terminal on your laptop. A real sender is set up in Step 12.
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=25)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
EMAIL_TIMEOUT = 8
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default=f"{SITE_NAME} <no-reply@localhost>")
