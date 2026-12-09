import re
from io import StringIO

import pyotp
import pytest
from django.conf import settings
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError

from apps.accounts.models import Membership, User
from apps.accounts.roles import Role
from apps.accounts.tests.factories import UserFactory
from apps.core.tenancy import tenant_context
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db


class TestUser:
    def test_email_is_stored_lowercase(self):
        user = User.objects.create_user("  Mary@Example.COM ", "x")
        assert user.email == "mary@example.com"

    def test_email_is_unique_regardless_of_case(self):
        User.objects.create_user("mary@example.com", "x")
        with pytest.raises(IntegrityError):
            User.objects.create_user("MARY@example.com", "x")

    def test_email_is_required(self):
        with pytest.raises(ValueError):
            User.objects.create_user("", "x")

    def test_superuser_flags(self):
        user = User.objects.create_superuser("root@example.com", "x")
        assert user.is_staff and user.is_superuser

    def test_user_without_password_cannot_log_in_with_one(self):
        user = User.objects.create_user("nopass@example.com")
        assert not user.has_usable_password()


def test_production_hashes_passwords_with_argon2():
    from config.settings import base

    assert base.PASSWORD_HASHERS[0].endswith("Argon2PasswordHasher")
    assert settings.AUTH_USER_MODEL == "accounts.User"


def test_one_membership_per_user_per_isp(tenant_a):
    user = UserFactory()
    with tenant_context(tenant_a):
        Membership.objects.create(user=user, role=Role.OWNER)
        with pytest.raises(IntegrityError):
            Membership.objects.create(user=user, role=Role.ADMIN)


@pytest.mark.parametrize("pin", ["P051234567X", "A123456789B"])
def test_valid_kra_pins(pin):
    Tenant(name="x", slug="x", kra_pin=pin).full_clean()


@pytest.mark.parametrize("pin", ["051234567X", "P05123456X", "X051234567Y", "P0512345678"])
def test_invalid_kra_pins(pin):
    with pytest.raises(ValidationError):
        Tenant(name="x", slug="x", kra_pin=pin).full_clean()


class TestCreateTenantCommand:
    def run(self, **options):
        out = StringIO()
        call_command("create_tenant", stdout=out, **options)
        return out.getvalue()

    def test_without_a_terminal_owner_gets_a_link_and_no_password_is_printed(
        self, api, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            output = self.run(name="Kahawa Net", slug="kahawa", owner_email="mary@example.com")

        assert "emailed to mary@example.com" in output
        link = re.search(r"uid=(?P<uid>[^&\s]+)&token=(?P<token>\S+)", mail.outbox[0].body)
        new_password = "Owner-Chosen-Secret-1"
        api.post(
            "/api/v1/auth/password-reset/confirm",
            {**link.groupdict(), "new_password": new_password},
            format="json",
        )
        response = api.post(
            "/api/v1/auth/login",
            {"email": "mary@example.com", "password": new_password},
            format="json",
        )
        assert response.status_code == 200
        # An owner must set up two-factor login first: logged in, with nothing else allowed yet.
        session = response.json()["session"]
        assert session["tenant"]["slug"] == "kahawa"
        assert session["role"] == "owner"
        assert session["two_factor"] == {"enabled": False, "required": True}

    def test_existing_user_is_added_as_owner_without_changing_password(self):
        user = UserFactory(email="mary@example.com")
        old_hash = user.password

        output = self.run(name="Second ISP", slug="second", owner_email="MARY@example.com")

        user.refresh_from_db()
        assert "already had an account" in output
        assert user.password == old_hash

    def test_duplicate_slug_is_refused(self):
        self.run(name="A", slug="same", owner_email="a@example.com")
        with pytest.raises(CommandError):
            self.run(name="B", slug="same", owner_email="b@example.com")
        assert not User.objects.filter(email="b@example.com").exists()  # nothing half-created


class TestClientIp:
    def ip(self, settings, proxies, remote="10.0.0.1", forwarded=None):
        from django.test import RequestFactory

        from apps.core.http import client_ip

        settings.NUM_PROXIES = proxies
        meta = {"REMOTE_ADDR": remote}
        if forwarded is not None:
            meta["HTTP_X_FORWARDED_FOR"] = forwarded
        return client_ip(RequestFactory().get("/", **meta))

    def test_no_proxy_uses_remote_addr_and_ignores_spoofed_header(self, settings):
        assert self.ip(settings, 0, forwarded="1.2.3.4") == "10.0.0.1"

    def test_one_proxy_uses_the_address_it_saw(self, settings):
        assert self.ip(settings, 1, forwarded="6.6.6.6, 41.90.1.2") == "41.90.1.2"

    def test_one_proxy_without_header_falls_back(self, settings):
        assert self.ip(settings, 1) == "10.0.0.1"

    def test_more_proxies_than_addresses_uses_leftmost(self, settings):
        assert self.ip(settings, 3, forwarded="41.90.1.2") == "41.90.1.2"

    def test_junk_in_forwarded_header_falls_back_to_the_proxy_address(self, settings):
        assert self.ip(settings, 1, forwarded="not-an-ip") == "10.0.0.1"

    def test_addresses_are_normalised(self, settings):
        assert self.ip(settings, 1, forwarded="2001:DB8::1") == "2001:db8::1"


class TestCreateDemoUsers:
    def test_refuses_outside_development(self, monkeypatch):
        monkeypatch.setenv("DEMO_PASSWORD", "Demo-Password-123")
        with pytest.raises(CommandError, match="development only"):
            call_command("create_demo_users", stdout=StringIO())

    def test_needs_a_password_from_the_environment(self, settings, monkeypatch):
        settings.DEBUG = True
        monkeypatch.delenv("DEMO_PASSWORD", raising=False)
        with pytest.raises(CommandError, match="DEMO_PASSWORD"):
            call_command("create_demo_users", stdout=StringIO())

    def test_creates_both_accounts_and_can_run_again(self, settings, monkeypatch, api):
        settings.DEBUG = True
        monkeypatch.setenv("DEMO_PASSWORD", "Demo-Password-123")
        call_command("create_demo_users", stdout=StringIO())
        call_command("create_demo_users", stdout=StringIO())  # idempotent

        expected = [("owner@demo.example", "Demo ISP"), ("staff@demo.example", None)]
        for email, expected_tenant in expected:
            api.post("/api/v1/auth/logout")
            body = api.post(
                "/api/v1/auth/login",
                {"email": email, "password": "Demo-Password-123"},
                format="json",
            ).json()
            assert (body["session"]["tenant"] or {}).get("name") == expected_tenant
        assert User.objects.get(email="staff@demo.example").is_staff

    def test_a_known_two_factor_secret_for_the_end_to_end_tests(self, settings, monkeypatch, api):
        settings.DEBUG = True
        monkeypatch.setenv("DEMO_PASSWORD", "Demo-Password-123")
        secret = pyotp.random_base32()
        monkeypatch.setenv("DEMO_TOTP_SECRET", secret)
        call_command("create_demo_users", stdout=StringIO())

        step = api.post(
            "/api/v1/auth/login",
            {"email": "owner@demo.example", "password": "Demo-Password-123"},
            format="json",
        )
        assert step.json()["next_step"] == "two_factor"
        code = pyotp.TOTP(secret).now()
        response = api.post("/api/v1/auth/login/code", {"code": code}, format="json")
        assert response.status_code == 200

        call_command("create_demo_users", stdout=StringIO())  # same secret: code still spent
        api.post("/api/v1/auth/logout")
        api.post(
            "/api/v1/auth/login",
            {"email": "owner@demo.example", "password": "Demo-Password-123"},
            format="json",
        )
        response = api.post("/api/v1/auth/login/code", {"code": code}, format="json")
        assert response.status_code == 400

    def test_a_bad_two_factor_secret_is_refused(self, settings, monkeypatch):
        settings.DEBUG = True
        monkeypatch.setenv("DEMO_PASSWORD", "Demo-Password-123")
        monkeypatch.setenv("DEMO_TOTP_SECRET", "not base32!")
        with pytest.raises(CommandError, match="base32"):
            call_command("create_demo_users", stdout=StringIO())
