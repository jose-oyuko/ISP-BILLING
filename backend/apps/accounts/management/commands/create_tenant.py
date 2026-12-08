"""Create an ISP and its owner account.

    python manage.py create_tenant --name "Kahawa Net" --slug kahawa --owner-email mary@example.com

The owner's password is asked for interactively. Without a terminal (scripts, CI), no password
is set or printed: the owner gets an email link to choose one. Self-signup replaces this
command in phase 12.2.
"""

import getpass
import sys

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services import create_tenant_with_owner


class Command(BaseCommand):
    help = "Create an ISP (tenant) with an owner account."

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True)
        parser.add_argument("--slug", required=True)
        parser.add_argument("--owner-email", required=True)
        parser.add_argument("--owner-name", default="")

    def _ask_password(self) -> str | None:
        if not sys.stdin.isatty():
            return None  # the owner will set it through an emailed link
        password = getpass.getpass("Owner password: ")
        if password != getpass.getpass("Owner password (again): "):
            raise CommandError("Passwords don't match.")
        return password

    def handle(self, *args, **options):
        password = self._ask_password()
        try:
            tenant, user, created = create_tenant_with_owner(
                name=options["name"],
                slug=options["slug"],
                owner_email=options["owner_email"],
                owner_name=options["owner_name"],
                password=password,
            )
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from None

        self.stdout.write(self.style.SUCCESS(f"Created ISP '{tenant.name}' ({tenant.slug})."))
        if not created:
            self.stdout.write(f"{user.email} already had an account; added as owner.")
        elif password is None:
            self.stdout.write(f"A link to set the password was emailed to {user.email}.")
        else:
            self.stdout.write(f"Owner {user.email} can now log in.")
