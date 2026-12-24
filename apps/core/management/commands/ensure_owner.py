"""Make the owner's admin login from OWNER_LOGIN_EMAIL and OWNER_LOGIN_PASSWORD, on hosts with no terminal.

Safe to run on every start: an existing account keeps its password.
"""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = __doc__

    def handle(self, *args, **options):
        email = os.environ.get("OWNER_LOGIN_EMAIL", "").strip().lower()
        password = os.environ.get("OWNER_LOGIN_PASSWORD", "")
        if not email or not password:
            self.stdout.write("No OWNER_LOGIN_EMAIL and OWNER_LOGIN_PASSWORD, so no admin login was made.")
            return
        if len(password) < 12:
            self.stderr.write("OWNER_LOGIN_PASSWORD must be at least 12 characters. No admin login was made.")
            return
        User = get_user_model()
        if User.objects.filter(username=email).exists():
            self.stdout.write("The owner's login exists.")
            return
        if User.objects.filter(email__iexact=email).exists():
            # Never turn an account someone signed up with into an admin.
            self.stderr.write("An ordinary account already uses this email. Use another for OWNER_LOGIN_EMAIL.")
            return
        User.objects.create_superuser(email, email, password)
        self.stdout.write("Made the owner's login.")
