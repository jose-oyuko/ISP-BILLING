"""Two-factor login (D-067): required for owners, admins and platform staff."""

import re
import time
from unittest import mock

import pyotp
import pytest
from django.db import connection

from apps.accounts.models import TwoFactorDevice
from apps.accounts.roles import Role
from apps.accounts.tests.factories import (
    PASSWORD,
    UserFactory,
    enable_two_factor,
    make_member,
    next_code,
)
from apps.audit.models import AuditLog
from apps.core.tenancy import tenant_context, unscoped

pytestmark = pytest.mark.django_db


def error_code(response) -> str:
    return response.json()["error"]["code"]


def password_step(api, user, password=PASSWORD):
    return api.post(
        "/api/v1/auth/login", {"email": user.email, "password": password}, format="json"
    )


def code_step(api, code):
    return api.post("/api/v1/auth/login/code", {"code": code}, format="json")


def audit_actions(**filters) -> list[str]:
    with unscoped():
        return list(AuditLog.objects.filter(**filters).values_list("action", flat=True))


class TestOwnersMustSetItUp:
    @pytest.fixture
    def owner(self, api, tenant_a):
        user = make_member(tenant_a, Role.OWNER, two_factor=False).user
        assert password_step(api, user).json()["next_step"] == "done"
        return user

    def test_until_then_nothing_else_works(self, api, owner):
        me = api.get("/api/v1/auth/me").json()
        assert me["two_factor"] == {"enabled": False, "required": True}

        for url in ["/api/v1/tenant", "/api/v1/staff", "/api/v1/audit"]:
            response = api.get(url)
            assert response.status_code == 403, url
            assert error_code(response) == "two_factor_setup_required"

    def test_setting_it_up(self, api, owner, tenant_a):
        setup = api.post("/api/v1/auth/two-factor/setup").json()
        assert setup["qr_code"].startswith("data:image/svg+xml")
        assert setup["otpauth_uri"].startswith("otpauth://totp/")
        assert "issuer=ISP%20Billing" in setup["otpauth_uri"]

        wrong = api.post("/api/v1/auth/two-factor/confirm", {"code": "000000"}, format="json")
        assert error_code(wrong) == "invalid_two_factor_code"

        code = pyotp.TOTP(setup["secret"]).now()
        response = api.post("/api/v1/auth/two-factor/confirm", {"code": code}, format="json")

        codes = response.json()["backup_codes"]
        assert len(codes) == 10 and len(set(codes)) == 10
        assert all(re.fullmatch(r"[a-z2-9]{5}-[a-z2-9]{5}", c) for c in codes)
        assert api.get("/api/v1/tenant").status_code == 200
        assert api.get("/api/v1/auth/me").json()["two_factor"]["enabled"] is True
        assert "auth.two_factor_enabled" in audit_actions(tenant=tenant_a)

    def test_it_cannot_be_set_up_twice(self, api, owner):
        secret = api.post("/api/v1/auth/two-factor/setup").json()["secret"]
        code = pyotp.TOTP(secret).now()
        api.post("/api/v1/auth/two-factor/confirm", {"code": code}, format="json")
        response = api.post("/api/v1/auth/two-factor/setup")
        assert response.status_code == 409

    def test_a_password_only_session_ends_when_it_is_switched_on_elsewhere(self, api, owner, login):
        """Someone with a stolen password logs in before the owner sets up 2FA. Once the
        owner sets it up (in their own browser), that session must not become trusted."""
        attacker = api  # logged in by the fixture with the password only
        enable_two_factor(owner)  # the owner, elsewhere

        response = attacker.get("/api/v1/tenant")
        assert error_code(response) == "not_authenticated"
        assert error_code(attacker.get("/api/v1/auth/me")) == "not_authenticated"

    def test_the_session_that_set_it_up_stays_logged_in(self, api, owner):
        secret = api.post("/api/v1/auth/two-factor/setup").json()["secret"]
        code = pyotp.TOTP(secret).now()
        api.post("/api/v1/auth/two-factor/confirm", {"code": code}, format="json")
        assert api.get("/api/v1/tenant").status_code == 200

    def test_setting_it_up_again_after_a_reset_ends_older_sessions(
        self, api, owner_a, login, tenant_a
    ):
        login(owner_a)  # passed the code step
        enable_two_factor(owner_a)  # reset and set up again (new confirmed_at)
        assert error_code(api.get("/api/v1/tenant")) == "not_authenticated"

    def test_platform_staff_must_set_it_up_too(self, api):
        staff = UserFactory(is_staff=True)
        password_step(api, staff)
        response = api.patch("/api/v1/branding", {"product_name": "X"}, format="json")
        assert error_code(response) == "two_factor_setup_required"

    @pytest.mark.parametrize("role", [Role.FINANCE, Role.SUPPORT, Role.TECHNICIAN, Role.READ_ONLY])
    def test_other_roles_dont_have_to(self, api, tenant_a, role):
        user = make_member(tenant_a, role).user
        password_step(api, user)
        assert api.get("/api/v1/tenant").status_code == 200
        assert api.get("/api/v1/auth/me").json()["two_factor"]["required"] is False

    def test_the_secret_is_encrypted_in_the_database(self, api, owner):
        api.post("/api/v1/auth/two-factor/setup")
        device = TwoFactorDevice.objects.get(user=owner)
        with connection.cursor() as cursor:
            cursor.execute("SELECT secret FROM accounts_twofactordevice WHERE id = %s", [device.pk])
            stored = cursor.fetchone()[0]
        assert device.secret not in stored


class TestLoggingInWithIt:
    @pytest.fixture
    def owner(self, owner_a):
        return owner_a  # owners in tests have two-factor login on

    def test_password_alone_does_not_log_in(self, api, owner):
        response = password_step(api, owner)

        assert response.json() == {"next_step": "two_factor", "session": None}
        assert error_code(api.get("/api/v1/auth/me")) == "not_authenticated"

    def test_the_right_code_logs_in_and_is_audited(self, api, owner, tenant_a):
        password_step(api, owner)
        response = code_step(api, next_code(owner))

        assert response.json()["session"]["tenant"]["name"] == "Kahawa Net"
        assert api.get("/api/v1/tenant").status_code == 200
        with unscoped():
            entry = AuditLog.objects.get(tenant=tenant_a, action="auth.login")
        assert entry.details == {"two_factor": "totp"}

    def test_a_wrong_code_is_refused_and_audited(self, api, owner, tenant_a):
        password_step(api, owner)
        response = code_step(api, "123456")

        assert error_code(response) == "invalid_two_factor_code"
        assert error_code(api.get("/api/v1/auth/me")) == "not_authenticated"
        with unscoped():
            entry = AuditLog.objects.get(tenant=tenant_a, action="auth.login_failed")
        assert entry.details["reason"] == "invalid_two_factor_code"

    def test_a_code_works_only_once(self, api, owner):
        password_step(api, owner)
        code = next_code(owner)
        assert code_step(api, code).status_code == 200
        api.post("/api/v1/auth/logout")

        password_step(api, owner)
        assert error_code(code_step(api, code)) == "invalid_two_factor_code"

    def test_too_many_wrong_codes_lock_the_account(self, api, owner):
        password_step(api, owner)
        for _ in range(5):
            code_step(api, "000000")
        response = code_step(api, next_code(owner))
        assert response.status_code == 429
        assert error_code(response) == "account_locked"

    def test_the_code_step_expires(self, api, owner):
        password_step(api, owner)
        later = time.time() + 6 * 60
        with mock.patch("apps.accounts.services.time.time", return_value=later):
            response = code_step(api, next_code(owner))
        assert error_code(response) == "two_factor_expired"

    def test_the_code_step_needs_the_password_step_first(self, api, owner):
        assert error_code(code_step(api, next_code(owner))) == "two_factor_expired"

    def test_a_wrong_password_never_reaches_the_code_step(self, api, owner):
        assert error_code(password_step(api, owner, "wrong")) == "invalid_credentials"
        assert error_code(code_step(api, next_code(owner))) == "two_factor_expired"


class TestBackupCodes:
    @pytest.fixture
    def codes(self, api, tenant_a):
        user = make_member(tenant_a, Role.OWNER, two_factor=False).user
        password_step(api, user)
        secret = api.post("/api/v1/auth/two-factor/setup").json()["secret"]
        confirm = api.post(
            "/api/v1/auth/two-factor/confirm",
            {"code": pyotp.TOTP(secret).now()},
            format="json",
        )
        api.post("/api/v1/auth/logout")
        return user, confirm.json()["backup_codes"]

    def test_a_backup_code_logs_in_once(self, api, codes, tenant_a):
        user, backup = codes
        password_step(api, user)
        assert code_step(api, backup[0].upper()).status_code == 200  # any case
        api.post("/api/v1/auth/logout")

        password_step(api, user)
        assert error_code(code_step(api, backup[0])) == "invalid_two_factor_code"
        with unscoped():
            details = AuditLog.objects.filter(action="auth.login").first().details
        assert details == {"two_factor": "backup_code"}

    def test_new_codes_replace_the_old_ones_and_need_an_app_code(self, api, codes):
        user, old = codes
        password_step(api, user)
        code_step(api, old[0])

        refused = api.post(
            "/api/v1/auth/two-factor/backup-codes", {"code": "000000"}, format="json"
        )
        assert error_code(refused) == "invalid_two_factor_code"

        new = api.post(
            "/api/v1/auth/two-factor/backup-codes", {"code": next_code(user)}, format="json"
        ).json()["backup_codes"]
        assert len(new) == 10 and not set(new) & set(old)
        assert "auth.backup_codes_regenerated" in audit_actions()

        api.post("/api/v1/auth/logout")
        password_step(api, user)
        assert error_code(code_step(api, old[1])) == "invalid_two_factor_code"
        assert code_step(api, new[0]).status_code == 200


class TestReviewFixes:
    def test_new_backup_codes_count_towards_the_lockout_and_failures_are_audited(
        self, api, owner_a, login, tenant_a
    ):
        login(owner_a)
        for _ in range(5):
            response = api.post(
                "/api/v1/auth/two-factor/backup-codes", {"code": "000000"}, format="json"
            )
            assert error_code(response) == "invalid_two_factor_code"
        response = api.post(
            "/api/v1/auth/two-factor/backup-codes", {"code": next_code(owner_a)}, format="json"
        )
        assert error_code(response) == "account_locked"
        failed = audit_actions(tenant=tenant_a, action="auth.login_failed")
        assert len(failed) == 6

    def test_the_code_step_rechecks_access(self, api, tenant_a):
        member = make_member(tenant_a, Role.OWNER)
        password_step(api, member.user)
        with tenant_context(tenant_a):
            member.is_active = False
            member.save()
        assert error_code(code_step(api, next_code(member.user))) == "no_access"
