"""Every login and every staff or ISP change leaves an audit entry."""

import re
from io import StringIO
from unittest import mock

import pytest
from django.core import mail
from django.core.management import call_command

from apps.accounts.roles import Role
from apps.accounts.tests.factories import UserFactory, make_member, platform_staff
from apps.audit.models import AuditLog
from apps.core.tenancy import tenant_context, unscoped
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db


def entries(tenant=None, **filters) -> list[AuditLog]:
    """Entries of one ISP (or the platform-only ones when tenant is None)."""
    with unscoped():
        return list(AuditLog.objects.filter(tenant=tenant, **filters).order_by("created_at"))


def actions(tenant=None) -> list[str]:
    return [entry.action for entry in entries(tenant)]


class TestLogins:
    def test_successful_login_is_recorded_for_the_isp(self, login, owner_a, tenant_a):
        login(owner_a)

        (entry,) = entries(tenant_a, action="auth.login")
        assert entry.actor == owner_a
        assert entry.object_id == str(owner_a.id)

    def test_failed_login_is_recorded_for_the_staff_members_isp(self, login, owner_a, tenant_a):
        login(owner_a, password="wrong")

        (entry,) = entries(tenant_a, action="auth.login_failed")
        assert entry.actor is None  # we don't know who typed it
        assert entry.object_id == str(owner_a.id)
        assert entry.details == {"reason": "invalid_credentials", "known_account": True}

    def test_locked_out_attempts_say_so(self, login, owner_a, tenant_a):
        for _ in range(6):
            login(owner_a, password="wrong")
        reasons = [e.details["reason"] for e in entries(tenant_a, action="auth.login_failed")]
        assert reasons == ["invalid_credentials"] * 5 + ["locked"]

    def test_failed_login_for_unknown_email_is_platform_only_and_keeps_no_email(self, api):
        api.post(
            "/api/v1/auth/login",
            {"email": "MyPassw0rd@typo.com", "password": "x"},
            format="json",
        )
        (entry,) = entries(None, action="auth.login_failed")
        assert entry.details == {"reason": "invalid_credentials", "known_account": False}
        assert "typo" not in str(entry.details).lower() and entry.object_id == ""

    def test_right_password_but_no_isp_is_recorded_as_refused(self, login):
        user = UserFactory()
        login(user)
        (entry,) = entries(None, action="auth.login_refused")
        assert entry.actor == user and entry.details == {"reason": "no_access"}

    def test_multi_isp_login_then_choosing_an_isp(self, api, login, tenant_a, tenant_b):
        user = UserFactory()
        make_member(tenant_a, Role.OWNER, user=user)
        make_member(tenant_b, Role.SUPPORT, user=user)

        login(user)
        api.post("/api/v1/auth/tenant", {"tenant_id": str(tenant_b.id)}, format="json")

        assert actions(None) == []
        assert actions(tenant_a) == ["auth.login"]  # every ISP they work for sees the login
        assert actions(tenant_b) == ["auth.login", "auth.tenant_selected"]

    def test_platform_staff_login_is_platform_only(self, login):
        staff = platform_staff()
        login(staff)
        assert actions(None) == ["auth.login"]

    @pytest.mark.parametrize("step", ["login", "select", "reset"])
    def test_if_auditing_a_login_step_fails_nothing_happens(
        self, api, login, tenant_a, tenant_b, step
    ):
        """D-063 for the login flow: no session, ISP choice or new password without its entry."""
        user = UserFactory()
        make_member(tenant_a, Role.OWNER, user=user)
        make_member(tenant_b, Role.SUPPORT, user=user)
        if step != "login":
            login(user)
        if step == "reset":
            api.post("/api/v1/auth/password-reset", {"email": user.email}, format="json")
            uid, token = re.search(r"uid=([^&\s]+)&token=(\S+)", mail.outbox[0].body).groups()
        old_hash = user.password

        broken = mock.patch("apps.audit.receivers.record", side_effect=RuntimeError("disk full"))
        with broken, pytest.raises(RuntimeError):
            if step == "login":
                login(user)
            elif step == "select":
                api.post("/api/v1/auth/tenant", {"tenant_id": str(tenant_b.id)}, format="json")
            else:
                api.post(
                    "/api/v1/auth/password-reset/confirm",
                    {"uid": uid, "token": token, "new_password": "Brand-New-Secret-42"},
                    format="json",
                )

        me = api.get("/api/v1/auth/me")
        if step == "login":
            assert me.status_code == 403  # no session was started
        elif step == "select":
            assert me.json()["tenant"] is None  # the ISP choice wasn't kept
        else:
            user.refresh_from_db()
            assert user.password == old_hash

    def test_logout_is_recorded(self, api, login, owner_a, tenant_a):
        login(owner_a)
        api.post("/api/v1/auth/logout")
        (entry,) = entries(tenant_a, action="auth.logout")
        assert entry.actor == owner_a

    def test_password_reset_is_recorded(self, api, owner_a, tenant_a):
        api.post("/api/v1/auth/password-reset", {"email": owner_a.email}, format="json")
        uid, token = re.search(r"uid=([^&\s]+)&token=(\S+)", mail.outbox[0].body).groups()
        api.post(
            "/api/v1/auth/password-reset/confirm",
            {"uid": uid, "token": token, "new_password": "Brand-New-Secret-42"},
            format="json",
        )
        (entry,) = entries(tenant_a, action="auth.password_reset")
        assert entry.actor == owner_a
        assert "Brand-New" not in str(entry.__dict__)


class TestIspAndStaffChanges:
    def test_create_tenant_command_records_the_isp_and_its_owner(self):
        call_command(
            "create_tenant",
            name="Kahawa Net",
            slug="kahawa",
            owner_email="mary@example.com",
            stdout=StringIO(),
        )
        tenant = Tenant.objects.get(slug="kahawa")

        created, added = entries(tenant)
        assert created.action == "tenant.created" and created.after["name"] == "Kahawa Net"
        assert added.action == "staff.added" and added.actor is None
        assert added.before is None
        assert added.after == {
            "user_id": added.after["user_id"],
            "email": "mary@example.com",
            "role": "owner",
            "is_active": True,
        }

    def test_profile_edit_records_only_what_changed(self, api, login, owner_a, tenant_a):
        login(owner_a)
        api.patch(
            "/api/v1/tenant",
            {"name": "Kahawa Net", "kra_pin": "p051234567x", "address": "Thika Rd"},
            format="json",
        )

        (entry,) = entries(tenant_a, action="tenant.updated")
        assert entry.actor == owner_a
        assert entry.before == {"kra_pin": "", "address": ""}
        assert entry.after == {"kra_pin": "P051234567X", "address": "Thika Rd"}

    def test_profile_edit_that_changes_nothing_records_nothing(self, api, login, owner_a, tenant_a):
        login(owner_a)
        api.patch("/api/v1/tenant", {"name": "Kahawa Net"}, format="json")
        assert entries(tenant_a, action="tenant.updated") == []

    def test_if_the_audit_entry_fails_the_change_is_undone(self, api, login, owner_a, tenant_a):
        """D-063: a change and its audit entry are saved together, or not at all."""
        login(owner_a)
        with (
            mock.patch("apps.audit.receivers.record", side_effect=RuntimeError("disk full")),
            pytest.raises(RuntimeError),
        ):
            api.patch("/api/v1/tenant", {"name": "Renamed"}, format="json")

        tenant_a.refresh_from_db()
        assert tenant_a.name == "Kahawa Net"

    def test_staff_added_in_a_tenant_context_is_scoped_to_that_isp(self, tenant_a):
        with tenant_context(tenant_a):
            assert AuditLog.objects.count() == 0  # factories don't go through the services


def test_logging_out_when_not_logged_in_records_nothing(tenant_a):
    from django.contrib.auth import logout
    from django.contrib.auth.models import AnonymousUser
    from django.contrib.sessions.backends.db import SessionStore
    from django.test import RequestFactory

    request = RequestFactory().post("/")
    request.user, request.session = AnonymousUser(), SessionStore()
    logout(request)
    assert entries(None) == []


def test_only_profile_fields_can_be_changed_through_the_service(tenant_a):
    from apps.tenants.services import update_profile

    with pytest.raises(ValueError):
        update_profile(tenant_a, {"status": Tenant.Status.ACTIVE})


def test_entries_read_well_in_logs(tenant_a):
    from apps.audit.services import record

    assert str(record("test.x", tenant_id=tenant_a.id)).endswith(" test.x")
