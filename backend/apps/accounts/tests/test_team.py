"""Managing an ISP's team (D-068): invitations, role changes, deactivation, 2FA resets."""

import re
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import BackupCode, Invitation, Membership, TwoFactorDevice
from apps.accounts.roles import Role
from apps.accounts.tests.factories import PASSWORD, UserFactory, make_member
from apps.audit.models import AuditLog
from apps.core.tenancy import tenant_context, unscoped

pytestmark = pytest.mark.django_db


def error_code(response) -> str:
    return response.json()["error"]["code"]


def audit(tenant, action):
    with unscoped():
        return list(AuditLog.objects.filter(tenant=tenant, action=action))


@pytest.fixture
def owner(api, login, tenant_a):
    member = make_member(tenant_a, Role.OWNER)
    login(member.user)
    return member


@pytest.fixture
def send_invite(api, django_capture_on_commit_callbacks, mailoutbox):
    """send_invite(email, role) -> (response, token from the email)."""

    def _send(email="wanjiku@example.com", role=Role.SUPPORT, client=None):
        with django_capture_on_commit_callbacks(execute=True):
            response = (client or api).post(
                "/api/v1/staff/invitations", {"email": email, "role": role}, format="json"
            )
        token = None
        if response.status_code == 201:
            match = re.search(r"/accept-invite\?token=(\S+)", mailoutbox[-1].body)
            token = match.group(1)
        return response, token

    return _send


def accept(client, token, password=PASSWORD, full_name="Wanjiku Kamau"):
    return client.post(
        "/api/v1/auth/invitation/accept",
        {"token": token, "password": password, "full_name": full_name},
        format="json",
    )


class TestInviting:
    def test_inviting_emails_a_link_and_is_audited(self, owner, send_invite, mailoutbox, tenant_a):
        response, token = send_invite("Wanjiku@Example.com ", Role.FINANCE)

        assert response.status_code == 201
        assert response.json()["email"] == "wanjiku@example.com"
        assert response.json()["invited_by"] == owner.user.email
        email = mailoutbox[-1]
        assert email.to == ["wanjiku@example.com"]
        assert email.subject == "Join Kahawa Net on ISP Billing"
        assert "as Finance" in email.body
        # Only a hash of the link's secret is stored.
        with tenant_context(tenant_a):
            assert token not in Invitation.objects.get().token_hash
        [entry] = audit(tenant_a, "staff.invitation_sent")
        assert entry.details == {"email": "wanjiku@example.com", "role": "finance"}

    def test_pending_invitations_are_listed(self, api, owner, send_invite):
        send_invite("a@example.com")
        send_invite("b@example.com")
        emails = {i["email"] for i in api.get("/api/v1/staff/invitations").json()["results"]}
        assert emails == {"a@example.com", "b@example.com"}

    def test_someone_already_on_the_team_or_invited_is_refused(self, owner, send_invite, tenant_a):
        teammate = make_member(tenant_a, Role.SUPPORT).user
        assert error_code(send_invite(teammate.email)[0]) == "already_member"

        send_invite("new@example.com")
        assert error_code(send_invite("new@example.com")[0]) == "already_invited"

    def test_admins_cannot_invite_owners(self, api, login, tenant_a, send_invite):
        login(make_member(tenant_a, Role.ADMIN).user)
        response, _ = send_invite("boss@example.com", Role.OWNER)
        assert response.status_code == 403
        assert error_code(response) == "not_allowed"
        assert send_invite("helper@example.com", Role.ADMIN)[0].status_code == 201

    @pytest.mark.parametrize("role", [Role.FINANCE, Role.SUPPORT, Role.TECHNICIAN, Role.READ_ONLY])
    def test_other_roles_cannot_invite(self, login, tenant_a, send_invite, role):
        login(make_member(tenant_a, role).user)
        assert send_invite()[0].status_code == 403


class TestAccepting:
    def test_lookup_says_what_the_link_is_for(self, api, owner, send_invite):
        _, token = send_invite()
        api.post("/api/v1/auth/logout")

        response = api.post("/api/v1/auth/invitation", {"token": token}, format="json")
        assert response.json() == {
            "tenant_name": "Kahawa Net",
            "email": "wanjiku@example.com",
            "role": "support",
            "account_exists": False,
        }

    def test_a_new_person_joins_and_can_log_in(self, api, owner, send_invite, login, tenant_a):
        _, token = send_invite()
        api.post("/api/v1/auth/logout")

        assert accept(api, token).status_code == 204

        with tenant_context(tenant_a):
            member = Membership.objects.get(user__email="wanjiku@example.com")
        assert member.role == Role.SUPPORT and member.user.full_name == "Wanjiku Kamau"
        assert login(member.user).json()["session"]["role"] == "support"
        [entry] = audit(tenant_a, "staff.added")
        assert entry.actor == member.user

    def test_a_weak_password_is_refused(self, api, owner, send_invite):
        _, token = send_invite()
        api.post("/api/v1/auth/logout")
        response = accept(api, token, password="123")
        assert error_code(response) == "invalid"
        assert "password" in response.json()["error"]["fields"]

    def test_someone_with_an_account_confirms_with_their_password(
        self, api, owner, send_invite, tenant_a, tenant_b
    ):
        existing = make_member(tenant_b, Role.SUPPORT).user
        _, token = send_invite(existing.email.upper(), Role.TECHNICIAN)
        api.post("/api/v1/auth/logout")

        info = api.post("/api/v1/auth/invitation", {"token": token}, format="json").json()
        assert info["account_exists"] is True
        assert error_code(accept(api, token, password="wrong")) == "invalid_credentials"
        assert accept(api, token, full_name="ignored").status_code == 204

        existing.refresh_from_db()
        assert existing.full_name != "ignored"
        with tenant_context(tenant_a):
            assert Membership.objects.get(user=existing).role == Role.TECHNICIAN

    def test_a_deactivated_person_comes_back_with_the_new_role(
        self, api, owner, send_invite, tenant_a
    ):
        former = make_member(tenant_a, Role.SUPPORT, is_active=False)
        _, token = send_invite(former.user.email, Role.FINANCE)
        api.post("/api/v1/auth/logout")
        accept(api, token)
        with tenant_context(tenant_a):
            former.refresh_from_db()
        assert former.is_active and former.role == Role.FINANCE

    def test_a_link_works_once(self, api, owner, send_invite):
        _, token = send_invite()
        api.post("/api/v1/auth/logout")
        accept(api, token)
        assert error_code(accept(api, token)) == "invitation_not_valid"

    def test_resending_retires_the_old_link(
        self, api, owner, send_invite, tenant_a, mailoutbox, django_capture_on_commit_callbacks
    ):
        response, old_token = send_invite()
        invitation_id = response.json()["id"]
        with django_capture_on_commit_callbacks(execute=True):
            api.post(f"/api/v1/staff/invitations/{invitation_id}/resend")
        new_token = re.search(r"token=(\S+)", mailoutbox[-1].body).group(1)
        api.post("/api/v1/auth/logout")

        assert error_code(accept(api, old_token)) == "invitation_not_valid"
        assert accept(api, new_token).status_code == 204
        assert len(audit(tenant_a, "staff.invitation_resent")) == 1

    def test_a_revoked_invitation_cannot_be_used(self, api, owner, send_invite, tenant_a):
        response, token = send_invite()
        revoked = api.post(f"/api/v1/staff/invitations/{response.json()['id']}/revoke")
        assert revoked.status_code == 200
        assert api.get("/api/v1/staff/invitations").json()["results"] == []
        api.post("/api/v1/auth/logout")

        assert error_code(accept(api, token)) == "invitation_not_valid"
        assert len(audit(tenant_a, "staff.invitation_revoked")) == 1

    def test_an_expired_invitation_cannot_be_used(self, api, owner, send_invite, tenant_a):
        _, token = send_invite()
        with tenant_context(tenant_a):
            Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        api.post("/api/v1/auth/logout")
        assert error_code(accept(api, token)) == "invitation_not_valid"

    def test_a_suspended_isps_invitations_cannot_be_used(self, api, owner, send_invite, tenant_a):
        _, token = send_invite()
        tenant_a.status = "suspended"
        tenant_a.save()
        api.post("/api/v1/auth/logout")
        assert error_code(accept(api, token)) == "invitation_not_valid"

    def test_a_made_up_token_is_refused(self, api):
        response = api.post("/api/v1/auth/invitation", {"token": "nope"}, format="json")
        assert error_code(response) == "invitation_not_valid"


class TestChangingPeople:
    def change(self, api, member, **data):
        return api.patch(f"/api/v1/staff/{member.pk}", data, format="json")

    def test_an_owner_changes_a_role_and_it_is_audited(self, api, owner, tenant_a):
        member = make_member(tenant_a, Role.SUPPORT)
        response = self.change(api, member, role=Role.FINANCE)

        assert response.json()["role"] == "finance"
        [entry] = audit(tenant_a, "staff.changed")
        assert entry.actor == owner.user

    def test_deactivating_and_reactivating(self, api, owner, tenant_a, login):
        member = make_member(tenant_a, Role.SUPPORT)
        assert self.change(api, member, is_active=False).json()["is_active"] is False
        assert error_code(login(member.user, client=type(api)())) == "no_access"
        assert self.change(api, member, is_active=True).json()["is_active"] is True

    def test_nobody_changes_themselves(self, api, owner):
        response = self.change(api, owner, role=Role.ADMIN)
        assert response.status_code == 403

    def test_admins_cannot_touch_owners_or_make_owners(self, api, login, tenant_a):
        boss = make_member(tenant_a, Role.OWNER)
        login(make_member(tenant_a, Role.ADMIN).user)
        member = make_member(tenant_a, Role.SUPPORT)

        assert error_code(self.change(api, boss, is_active=False)) == "not_allowed"
        assert error_code(self.change(api, member, role=Role.OWNER)) == "not_allowed"
        assert self.change(api, member, role=Role.ADMIN).status_code == 200

    def test_an_owner_can_step_down_while_another_owner_remains(self, api, owner, tenant_a):
        other_owner = make_member(tenant_a, Role.OWNER)
        assert self.change(api, other_owner, role=Role.ADMIN).status_code == 200

    def test_the_last_owner_cannot_be_demoted_or_deactivated(self, tenant_a):
        from apps.accounts import team
        from apps.core.exceptions import DomainError

        only = make_member(tenant_a, Role.OWNER)
        actor = make_member(tenant_a, Role.OWNER, is_active=False)
        with tenant_context(tenant_a):
            for change in [{"role": Role.ADMIN}, {"is_active": False}]:
                with pytest.raises(DomainError) as exc:
                    team.change_member(actor, only.pk, **change)
                assert exc.value.code == "last_owner"

    def test_another_isps_people_are_not_found(self, api, owner, tenant_b):
        stranger = make_member(tenant_b, Role.SUPPORT)
        assert self.change(api, stranger, role=Role.FINANCE).status_code == 404
        assert api.post(f"/api/v1/staff/{stranger.pk}/reset-two-factor").status_code == 404

    def test_the_staff_list_costs_the_same_however_big_the_team(
        self, api, owner, tenant_a, django_assert_max_num_queries
    ):
        api.get("/api/v1/staff")  # warm up (session, ISP)
        for role in [Role.ADMIN, Role.SUPPORT, Role.FINANCE, Role.TECHNICIAN]:
            make_member(tenant_a, role)
        with django_assert_max_num_queries(6):
            assert len(api.get("/api/v1/staff").json()["results"]) == 5

    def test_the_staff_list_shows_two_factor(self, api, owner, tenant_a):
        make_member(tenant_a, Role.SUPPORT)
        rows = api.get("/api/v1/staff").json()["results"]
        by_role = {r["role"]: r["two_factor_enabled"] for r in rows}
        assert by_role == {"owner": True, "support": False}


class TestResettingTwoFactor:
    def reset(self, api, member):
        return api.post(f"/api/v1/staff/{member.pk}/reset-two-factor")

    def test_a_lost_phone(self, api, owner, tenant_a):
        member = make_member(tenant_a, Role.ADMIN)
        BackupCode.objects.create(user=member.user, code_hash="x")

        assert self.reset(api, member).status_code == 204

        device = TwoFactorDevice.objects.get(user=member.user)
        assert device.confirmed_at is None  # they must set it up again at next login
        assert not BackupCode.objects.filter(user=member.user, used_at__isnull=True).exists()
        assert BackupCode.objects.filter(user=member.user).exists()  # spent, not deleted
        [entry] = audit(tenant_a, "staff.two_factor_reset")
        assert entry.actor == owner.user

    def test_not_for_yourself(self, api, owner):
        assert error_code(self.reset(api, owner)) == "not_allowed"

    def test_not_for_people_who_also_work_elsewhere(self, api, owner, tenant_a, tenant_b):
        member = make_member(tenant_a, Role.ADMIN)
        make_member(tenant_b, Role.SUPPORT, user=member.user)
        assert error_code(self.reset(api, member)) == "not_allowed"
        assert TwoFactorDevice.objects.get(user=member.user).is_enabled

    def test_not_for_platform_staff(self, api, owner, tenant_a):
        member = make_member(tenant_a, Role.ADMIN, user=UserFactory(is_staff=True))
        assert error_code(self.reset(api, member)) == "not_allowed"

    def test_admins_cannot_reset_owners(self, api, login, tenant_a):
        boss = make_member(tenant_a, Role.OWNER)
        login(make_member(tenant_a, Role.ADMIN).user)
        assert error_code(self.reset(api, boss)) == "not_allowed"

    def test_the_person_is_asked_to_set_it_up_again(self, api, owner, tenant_a, login):
        member = make_member(tenant_a, Role.ADMIN)
        self.reset(api, member)

        other = type(api)()
        assert login(member.user, client=other).json()["next_step"] == "done"
        response = other.get("/api/v1/tenant")
        assert error_code(response) == "two_factor_setup_required"


def test_invitations_are_kept_per_isp(api, login, tenant_a, tenant_b, send_invite):
    login(make_member(tenant_a, Role.OWNER).user)
    response, _ = send_invite()

    other = type(api)()
    login(make_member(tenant_b, Role.OWNER).user, client=other)
    assert other.get("/api/v1/staff/invitations").json()["results"] == []
    invitation_id = response.json()["id"]
    assert error_code(other.post(f"/api/v1/staff/invitations/{invitation_id}/revoke")) == (
        "invitation_not_valid"
    )


class TestReviewFixes:
    def test_resending_retires_the_old_link_even_if_the_email_never_goes(
        self, api, owner, send_invite
    ):
        response, old_token = send_invite()
        api.post(f"/api/v1/staff/invitations/{response.json()['id']}/resend")  # task not run
        api.post("/api/v1/auth/logout")
        assert error_code(accept(api, old_token)) == "invitation_not_valid"

    def test_a_wrong_password_when_accepting_is_audited(
        self, api, owner, send_invite, tenant_a, tenant_b
    ):
        existing = make_member(tenant_b, Role.SUPPORT).user
        _, token = send_invite(existing.email)
        api.post("/api/v1/auth/logout")
        accept(api, token, password="wrong")
        assert len(audit(tenant_b, "auth.login_failed")) == 1

    def test_a_reset_for_a_deactivated_person_is_in_this_isps_log(self, api, owner, tenant_a):
        member = make_member(tenant_a, Role.ADMIN, is_active=False)
        assert api.post(f"/api/v1/staff/{member.pk}/reset-two-factor").status_code == 204
        assert len(audit(tenant_a, "staff.two_factor_reset")) == 1

    def test_sending_invitations_is_rate_limited(self, api, owner, settings, send_invite):
        rates = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        settings.REST_FRAMEWORK = {
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {**rates, "invitation_send": "2/hour"},
        }
        from rest_framework.throttling import ScopedRateThrottle

        ScopedRateThrottle.THROTTLE_RATES = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
        try:
            assert send_invite("a@example.com")[0].status_code == 201
            assert send_invite("b@example.com")[0].status_code == 201
            assert send_invite("c@example.com")[0].status_code == 429
            assert api.get("/api/v1/staff/invitations").status_code == 200  # listing isn't
        finally:
            ScopedRateThrottle.THROTTLE_RATES = rates
