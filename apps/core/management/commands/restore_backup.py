from django.core.management.base import BaseCommand, CommandError

from apps.core.backups import BackupError, fetch, restore


class Command(BaseCommand):
    help = ("Download, decrypt and restore a backup. For the monthly restore test, restore into a SCRATCH "
            "database (a Neon branch), never the live one: --target-url postgres://...")

    def add_arguments(self, parser):
        parser.add_argument("key", help='Backup name, e.g. daily/2027-01-05.dump.enc, or "latest".')
        parser.add_argument("--target-url", required=True, help="Database to restore INTO. It will be overwritten.")
        parser.add_argument("--yes", action="store_true", help="Skip the confirmation question.")

    def handle(self, *args, **opts):
        if not opts["yes"]:
            answer = input(f"This overwrites the database at the target URL with {opts['key']}. Type RESTORE: ")
            if answer.strip() != "RESTORE":
                raise CommandError("Cancelled.")
        try:
            restore(fetch(opts["key"]), opts["target_url"])
        except BackupError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("Restored. Now open the site against that database and check a few "
                                             "users and documents."))
