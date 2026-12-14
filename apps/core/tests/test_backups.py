import datetime as dt
from unittest import mock

import pytest
from cryptography.fernet import Fernet, InvalidToken

from apps.core import backups


@pytest.fixture
def r2(settings):
    settings.BACKUP_KEY = Fernet.generate_key().decode()
    settings.R2_BACKUP_BUCKET = "bk"
    settings.BACKUP_KEEP_DAILY, settings.BACKUP_KEEP_WEEKLY = 7, 4
    return settings


class FakeS3:
    def __init__(self, keys=()):
        self.store = {k: b"x" for k in keys}

    def put_object(self, Bucket, Key, Body):  # noqa: N803
        self.store[Key] = Body

    def delete_object(self, Bucket, Key):  # noqa: N803
        self.store.pop(Key)

    def list_objects_v2(self, Bucket, Prefix, **kw):  # noqa: N803
        return {"Contents": [{"Key": k} for k in self.store if k.startswith(Prefix)], "IsTruncated": False}

    def get_object(self, Bucket, Key):  # noqa: N803
        return {"Body": mock.Mock(read=lambda: self.store[Key])}


def test_encrypt_roundtrip_and_wrong_key(r2):
    blob = backups.encrypt(b"secret dump")
    assert b"secret dump" not in blob
    assert backups.decrypt(blob) == b"secret dump"
    r2.BACKUP_KEY = Fernet.generate_key().decode()
    with pytest.raises(InvalidToken):
        backups.decrypt(blob)


def test_missing_key_is_clear(settings):
    settings.BACKUP_KEY = ""
    with pytest.raises(backups.BackupError, match="BACKUP_KEY"):
        backups.encrypt(b"x")


def test_rotation_keeps_7_daily_and_4_weekly(r2):
    old_daily = [f"daily/2027-01-{d:02d}.dump.enc" for d in range(1, 10)]
    old_weekly = [f"weekly/2026-12-{d:02d}.dump.enc" for d in (6, 13, 20, 27)]
    s3 = FakeS3(old_daily + old_weekly)
    with mock.patch.object(backups, "dump", return_value=b"DUMP"):
        written = backups.run_backup(dt.date(2027, 1, 10), s3=s3)  # a Sunday
    assert written == ["daily/2027-01-10.dump.enc", "weekly/2027-01-10.dump.enc"]
    daily = sorted(k for k in s3.store if k.startswith("daily/"))
    weekly = sorted(k for k in s3.store if k.startswith("weekly/"))
    assert len(daily) == 7 and daily[-1] == "daily/2027-01-10.dump.enc" and daily[0] == "daily/2027-01-04.dump.enc"
    assert len(weekly) == 4 and "weekly/2026-12-06.dump.enc" not in weekly
    assert backups.fetch("latest", s3=s3) == b"DUMP"


def test_weekday_makes_no_weekly(r2):
    s3 = FakeS3()
    with mock.patch.object(backups, "dump", return_value=b"D"):
        assert backups.run_backup(dt.date(2027, 1, 12), s3=s3) == ["daily/2027-01-12.dump.enc"]


def test_non_postgres_url_refused():
    with pytest.raises(backups.BackupError):
        backups.dump("sqlite:///x.db")
