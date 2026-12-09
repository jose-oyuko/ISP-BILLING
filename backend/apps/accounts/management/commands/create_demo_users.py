"""Demo accounts for local development and the end-to-end tests. Refuses to run unless DEBUG.

    DEMO_PASSWORD=... python manage.py create_demo_users

Creates (or resets the password of) an owner of "Demo ISP" (owner@demo.example) and a platform
staff member (staff@demo.example). The password comes from the environment, never the command
line, so it doesn't end up in shell history.

Both must use two-factor login (D-067). Without DEMO_TOTP_SECRET they set it up at their first
login, like real users. With DEMO_TOTP_SECRET (base32, e.g. from pyotp.random_base32()) both get
that secret, so the end-to-end tests can work out their codes.
"""

import os
import re

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import TwoFactorDevice, User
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
        secret = os.environ.get("DEMO_TOTP_SECRET", "").strip().upper()
        if secret and not re.fullmatch(r"[A-Z2-7]{16,}", secret):
            raise CommandError("DEMO_TOTP_SECRET must be base32 (A-Z, 2-7), 16 characters or more.")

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
            device = TwoFactorDevice.objects.filter(user=user).first()
            if secret and (device is None or device.secret != secret or not device.is_enabled):
                TwoFactorDevice.objects.update_or_create(
                    user=user,
                    defaults={
                        "secret": secret,
                        "confirmed_at": timezone.now(),
                        "last_used_step": 0,
                    },
                )
        self.stdout.write(f"Demo accounts ready: {OWNER_EMAIL} (ISP owner), {STAFF_EMAIL} (staff).")
