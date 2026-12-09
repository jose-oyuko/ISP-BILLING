"""Demo accounts for local development and the end-to-end tests. Refuses to run unless DEBUG.

    DEMO_PASSWORD=... python manage.py create_demo_users

Creates (or resets the password of) an owner of "Demo ISP" (owner@demo.example) and a platform
staff member (staff@demo.example). The password comes from the environment, never the command
line, so it doesn't end up in shell history.
"""

import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.accounts.services import create_tenant_with_owner
from apps.tenants.models import Tenant

OWNER_EMAIL = "owner@demo.example"
STAFF_EMAIL = "staff@demo.example"


class Command(BaseCommand):
    help = "Create demo accounts (development only)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo accounts are for development only (DEBUG is off).")
        password = os.environ.get("DEMO_PASSWORD", "")
        if len(password) < 10:
            raise CommandError("Set DEMO_PASSWORD (at least 10 characters) in the environment.")

        if not Tenant.objects.filter(slug="demo").exists():
            create_tenant_with_owner(
                name="Demo ISP",
                slug="demo",
                owner_email=OWNER_EMAIL,
                owner_name="Demo Owner",
                password=password,
            )
        staff, _ = User.objects.get_or_create(
            email=STAFF_EMAIL, defaults={"full_name": "Platform Staff", "is_staff": True}
        )
        for user in User.objects.filter(email__in=[OWNER_EMAIL, STAFF_EMAIL]):
            user.set_password(password)
            user.save(update_fields=["password"])
        self.stdout.write(f"Demo accounts ready: {OWNER_EMAIL} (ISP owner), {STAFF_EMAIL} (staff).")
