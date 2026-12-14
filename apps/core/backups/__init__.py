"""Encrypted database backups to a private Cloudflare R2 bucket.

pg_dump (custom format) -> encrypted with BACKUP_KEY (Fernet: AES-128-CBC plus an
HMAC-SHA256 integrity check) -> uploaded to R2. Kept: the last BACKUP_KEEP_DAILY daily
copies and BACKUP_KEEP_WEEKLY weekly copies (made on Sundays).

The key never leaves your .env. Keep a second copy of it offline (for example
on paper or in a password manager): without it a backup cannot be opened.
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import tempfile

from cryptography.fernet import Fernet
from django.conf import settings

DAILY, WEEKLY = "daily/", "weekly/"
SUFFIX = ".dump.enc"


class BackupError(RuntimeError):
    pass


def _fernet() -> Fernet:
    key = getattr(settings, "BACKUP_KEY", "")
    if not key:
        raise BackupError("BACKUP_KEY is empty. Generate one with: python manage.py backup_db --new-key")
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt(data: bytes) -> bytes:
    return _fernet().decrypt(data)


def client():
    import boto3

    acct = settings.R2_ACCOUNT_ID
    if not (acct and settings.R2_ACCESS_KEY_ID and settings.R2_SECRET_ACCESS_KEY and settings.R2_BACKUP_BUCKET):
        raise BackupError("R2 settings are missing (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, "
                          "R2_BACKUP_BUCKET).")
    return boto3.client("s3", endpoint_url=f"https://{acct}.r2.cloudflarestorage.com",
                        aws_access_key_id=settings.R2_ACCESS_KEY_ID,
                        aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY, region_name="auto")


def _db_url(url: str | None = None) -> str:
    url = url or os.environ.get("DATABASE_URL", "")
    if not url.startswith(("postgres://", "postgresql://")):
        raise BackupError("Backups need a PostgreSQL DATABASE_URL.")
    return url


def dump(url: str | None = None) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".dump") as f:
        proc = subprocess.run(["pg_dump", "--format=custom", "--no-owner", "--no-privileges",  # noqa: S603,S607
                               f"--file={f.name}", _db_url(url)], capture_output=True, text=True, timeout=1800)
        if proc.returncode:
            raise BackupError(f"pg_dump failed: {proc.stderr.strip()[-500:]}")
        return open(f.name, "rb").read()


def restore(data: bytes, url: str) -> None:
    with tempfile.NamedTemporaryFile(suffix=".dump") as f:
        f.write(data)
        f.flush()
        proc = subprocess.run(["pg_restore", "--clean", "--if-exists", "--no-owner", "--no-privileges",  # noqa: S603,S607
                               f"--dbname={_db_url(url)}", f.name], capture_output=True, text=True, timeout=1800)
        if proc.returncode:
            raise BackupError(f"pg_restore failed: {proc.stderr.strip()[-500:]}")


def _keys(s3, prefix: str) -> list[str]:
    out, token = [], None
    while True:
        kw = {"Bucket": settings.R2_BACKUP_BUCKET, "Prefix": prefix}
        if token:
            kw["ContinuationToken"] = token
        page = s3.list_objects_v2(**kw)
        out += [o["Key"] for o in page.get("Contents", []) if o["Key"].endswith(SUFFIX)]
        if not page.get("IsTruncated"):
            return sorted(out)
        token = page.get("NextContinuationToken")


def to_prune(keys: list[str], keep: int) -> list[str]:
    """Oldest first; names are dates, so sorting by name sorts by age."""
    keys = sorted(keys)
    return keys[:-keep] if keep and len(keys) > keep else []


def run_backup(today: dt.date | None = None, s3=None) -> list[str]:
    """Make today's backup and prune old ones. Returns the keys written."""
    today = today or dt.date.today()
    s3 = s3 or client()
    blob = encrypt(dump())
    name = f"{today.isoformat()}{SUFFIX}"
    written = [DAILY + name]
    if today.weekday() == 6:  # Sunday
        written.append(WEEKLY + name)
    for key in written:
        s3.put_object(Bucket=settings.R2_BACKUP_BUCKET, Key=key, Body=blob)
    for prefix, keep in ((DAILY, settings.BACKUP_KEEP_DAILY), (WEEKLY, settings.BACKUP_KEEP_WEEKLY)):
        for key in to_prune(_keys(s3, prefix), keep):
            s3.delete_object(Bucket=settings.R2_BACKUP_BUCKET, Key=key)
    return written


def latest_key(s3) -> str:
    keys = _keys(s3, DAILY) + _keys(s3, WEEKLY)
    if not keys:
        raise BackupError("No backups found in the bucket.")
    return max(keys, key=lambda k: k.rsplit("/", 1)[-1])


def fetch(key: str, s3=None) -> bytes:
    s3 = s3 or client()
    if key == "latest":
        key = latest_key(s3)
    body = s3.get_object(Bucket=settings.R2_BACKUP_BUCKET, Key=key)["Body"].read()
    return decrypt(body)
