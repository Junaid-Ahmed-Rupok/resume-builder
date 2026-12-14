from cryptography.fernet import Fernet
from django.core.management.base import BaseCommand, CommandError

from apps.core.backups import BackupError, run_backup


class Command(BaseCommand):
    help = "Encrypt a pg_dump of the database and upload it to the private R2 backup bucket."

    def add_arguments(self, parser):
        parser.add_argument("--new-key", action="store_true", help="Print a fresh BACKUP_KEY for your .env and stop.")

    def handle(self, *args, **opts):
        if opts["new_key"]:
            self.stdout.write(Fernet.generate_key().decode())
            self.stdout.write("Put this in .env as BACKUP_KEY=... and keep a second copy offline.")
            return
        try:
            keys = run_backup()
        except BackupError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("Backup written: " + ", ".join(keys)))
