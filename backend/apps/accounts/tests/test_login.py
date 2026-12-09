import pytest
from django.contrib.auth import authenticate
from django.test import RequestFactory
from rest_framework.test import APIClient

from apps.accounts import lockout
from apps.accounts.roles import Role
from apps.accounts.services import SESSION_TENANT_KEY
from apps.accounts.tests.factories import PASSWORD, UserFactory, make_member, platform_staff
from apps.tenants.models import Tenant

pytestmark = pytest.mark.django_db


def error_code(response) -> str:
    return response.json()["error"]["code"]


class TestLogin:
    def test_owner_logs_in_and_gets_their_isp(self, api, login, owner_a, tenant_a):
        response = login(owner_a)

        assert response.status_code == 200
        body = response.json()["session"]
        assert body["user"]["email"] == owner_a.email
        assert body["tenant"]["id"] == str(tenant_a.id)
        assert body["role"] == "owner"
        assert "tenant.update" in body["permissions"]
        assert api.get("/api/v1/auth/me").json()["tenant"]["name"] == "Kahawa Net"

    def test_email_is_case_insensitive(self, api, owner_a):
        response = api.post(
            "/api/v1/auth/login",
            {"email": owner_a.email.upper(), "password": PASSWORD},
            format="json",
        )
        assert response.status_code == 200

    def test_wrong_password_and_unknown_email_get_the_same_answer(self, api, login, owner_a):
        wrong = login(owner_a, password="nope")
        ghost = api.post(
            "/api/v1/auth/login", {"email": "ghost@example.com", "password": "x"}, format="json"
        )

        assert wrong.status_code == ghost.status_code == 400
        assert wrong.json() == ghost.json()
        assert error_code(wrong) == "invalid_credentials"

    def test_inactive_user_cannot_log_in(self, login, owner_a):
        owner_a.is_active = False
        owner_a.save()
        assert error_code(login(owner_a)) == "invalid_credentials"

    def test_user_without_any_isp_is_refused(self, login):
        assert error_code(login(UserFactory())) == "no_access"

    def test_user_whose_only_isp_is_suspended_is_refused(self, login, owner_a, tenant_a):
        tenant_a.status = Tenant.Status.SUSPENDED
        tenant_a.save()
        assert error_code(login(owner_a)) == "no_access"

    def test_inactive_membership_is_refused(self, login, tenant_a):
        member = make_member(tenant_a, is_active=False)
        assert error_code(login(member.user)) == "no_access"

    def test_platform_staff_without_isp_can_log_in(self, login):
        staff = platform_staff()
        response = login(staff)
        assert response.status_code == 200
        assert response.json()["session"]["tenant"] is None

    def test_login_rotates_the_session_key(self, api, login, owner_a):
        session = api.session
        session["probe"] = 1
        session.save()
        before = session.session_key

        login(owner_a)

        assert api.cookies["sessionid"].value != before

    def test_logout_ends_the_session(self, api, login, owner_a):
        login(owner_a)
        assert api.post("/api/v1/auth/logout").status_code == 204
        assert error_code(api.get("/api/v1/auth/me")) == "not_authenticated"

    def test_me_requires_login(self, api):
        response = api.get("/api/v1/auth/me")
        assert response.status_code == 403
        assert error_code(response) == "not_authenticated"


class TestCsrf:
    def test_login_without_csrf_token_is_rejected(self, owner_a):
        client = APIClient(enforce_csrf_checks=True)
        response = client.post(
            "/api/v1/auth/login", {"email": owner_a.email, "password": PASSWORD}, format="json"
        )
        assert response.status_code == 403

    def test_login_with_csrf_token_works_and_logout_needs_it_too(self, tenant_a):
        owner_a = make_member(tenant_a, two_factor=False).user  # one-step login
        client = APIClient(enforce_csrf_checks=True)
        token = client.get("/api/v1/auth/csrf").json()["csrf_token"]
        headers = {"X-CSRFToken": token}

        response = client.post(
            "/api/v1/auth/login",
            {"email": owner_a.email, "password": PASSWORD},
            format="json",
            headers=headers,
        )
        assert response.status_code == 200

        assert client.post("/api/v1/auth/logout").status_code == 403  # no token
        token = client.cookies["csrftoken"].value  # rotated at login
        assert client.post("/api/v1/auth/logout", headers={"X-CSRFToken": token}).status_code == 204


class TestBruteForceProtection:
    def test_account_locks_after_five_attempts_even_with_the_right_password(self, login, owner_a):
        for _ in range(5):
            assert error_code(login(owner_a, password="wrong")) == "invalid_credentials"

        response = login(owner_a)

        assert response.status_code == 429
        assert error_code(response) == "account_locked"

    def test_unknown_emails_lock_the_same_way(self, api):
        def attempt():
            return api.post(
                "/api/v1/auth/login", {"email": "ghost@example.com", "password": "x"}, format="json"
            )

        for _ in range(5):
            attempt()
        assert error_code(attempt()) == "account_locked"

    def test_lock_is_per_account(self, login, owner_a, tenant_a):
        other = make_member(tenant_a, Role.ADMIN).user
        for _ in range(5):
            login(owner_a, password="wrong")
        assert login(other).status_code == 200

    def test_successful_login_resets_the_failure_count(self, api, login, owner_a):
        for _ in range(4):
            login(owner_a, password="wrong")
        assert login(owner_a).status_code == 200
        api.post("/api/v1/auth/logout")
        for _ in range(4):
            login(owner_a, password="wrong")
        assert login(owner_a).status_code == 200

    def test_attacker_on_another_ip_cannot_lock_out_the_real_user(self, api, owner_a):
        def attempt(password, ip):
            return api.post(
                "/api/v1/auth/login",
                {"email": owner_a.email, "password": password},
                format="json",
                REMOTE_ADDR=ip,
            )

        for _ in range(6):
            attempt("wrong", "203.0.113.9")
        assert error_code(attempt(PASSWORD, "203.0.113.9")) == "account_locked"
        assert attempt(PASSWORD, "198.51.100.7").status_code == 200

    def test_guessing_spread_over_many_ips_locks_the_account(self, api, owner_a):
        for n in range(11):  # 11 IPs x 5 attempts > 50
            for _ in range(5):
                api.post(
                    "/api/v1/auth/login",
                    {"email": owner_a.email, "password": "wrong"},
                    format="json",
                    REMOTE_ADDR=f"203.0.113.{n}",
                )
        response = api.post(
            "/api/v1/auth/login",
            {"email": owner_a.email, "password": PASSWORD},
            format="json",
            REMOTE_ADDR="198.51.100.7",
        )
        assert error_code(response) == "account_locked"

    def test_every_login_path_is_protected_not_just_the_api(self, owner_a):
        """Lockout lives in the auth backend, so any future login form gets it too."""
        for _ in range(5):
            assert (
                authenticate(RequestFactory().post("/"), username=owner_a.email, password="x")
                is None
            )
        request = RequestFactory().post("/")
        assert authenticate(request, username=owner_a.email, password=PASSWORD) is None
        assert request.login_locked is True

    def test_authenticating_without_a_request_is_refused(self, owner_a):
        assert authenticate(None, username=owner_a.email, password=PASSWORD) is None

    def test_attempts_are_counted_before_the_password_check(self, owner_a):
        """Parallel guesses can't slip past: the 6th attempt is refused whatever happens."""
        results = [lockout.register_attempt(owner_a.email, "203.0.113.1") for _ in range(6)]
        assert results == [True, True, True, True, True, False]

    def test_too_many_login_requests_from_one_ip_are_throttled(self, api):
        for n in range(10):
            api.post(
                "/api/v1/auth/login", {"email": f"u{n}@example.com", "password": "x"}, format="json"
            )
        response = api.post(
            "/api/v1/auth/login", {"email": "u99@example.com", "password": "x"}, format="json"
        )
        assert response.status_code == 429
        assert error_code(response) == "throttled"


class TestSeveralIsps:
    @pytest.fixture
    def two_isp_user(self, tenant_a, tenant_b):
        user = UserFactory()
        make_member(tenant_a, Role.OWNER, user=user)
        make_member(tenant_b, Role.TECHNICIAN, user=user)
        return user

    def test_login_lists_isps_and_asks_to_choose(self, api, login, two_isp_user):
        body = login(two_isp_user).json()["session"]

        assert body["tenant"] is None
        assert sorted(m["tenant_name"] for m in body["memberships"]) == ["Juja WiFi", "Kahawa Net"]
        assert error_code(api.get("/api/v1/tenant")) == "no_tenant_selected"

    def test_choosing_an_isp(self, api, login, two_isp_user, tenant_b):
        login(two_isp_user)

        body = api.post("/api/v1/auth/tenant", {"tenant_id": str(tenant_b.id)}, format="json")

        assert body.json()["role"] == "technician"
        assert api.get("/api/v1/tenant").json()["name"] == "Juja WiFi"

    def test_cannot_choose_an_isp_you_dont_belong_to(self, api, login, owner_a, tenant_b):
        login(owner_a)
        response = api.post("/api/v1/auth/tenant", {"tenant_id": str(tenant_b.id)}, format="json")
        assert response.status_code == 403
        assert error_code(response) == "tenant_not_available"


class TestSessionStaysHonest:
    def test_deactivating_a_user_ends_their_session(self, api, login, owner_a):
        login(owner_a)
        owner_a.is_active = False
        owner_a.save()
        assert error_code(api.get("/api/v1/auth/me")) == "not_authenticated"

    def test_logging_in_as_someone_else_replaces_the_session(self, api, login, owner_a, tenant_b):
        login(owner_a)
        other = make_member(tenant_b, Role.ADMIN).user
        login(other)

        me = api.get("/api/v1/auth/me").json()
        assert me["user"]["email"] == other.email
        assert me["tenant"]["name"] == "Juja WiFi"

    def test_select_tenant_needs_csrf_token(self, owner_a, tenant_a):
        client = APIClient(enforce_csrf_checks=True)
        token = client.get("/api/v1/auth/csrf").json()["csrf_token"]
        client.post(
            "/api/v1/auth/login",
            {"email": owner_a.email, "password": PASSWORD},
            format="json",
            headers={"X-CSRFToken": token},
        )
        response = client.post(
            "/api/v1/auth/tenant", {"tenant_id": str(tenant_a.id)}, format="json"
        )
        assert response.status_code == 403

    def test_admin_site_is_not_exposed(self, api):
        assert api.get("/admin/login/").status_code == 404

    def test_tampered_session_tenant_gives_no_access(self, api, login, owner_a, tenant_b):
        login(owner_a)
        session = api.session
        session[SESSION_TENANT_KEY] = str(tenant_b.id)
        session.save()

        assert error_code(api.get("/api/v1/tenant")) == "no_tenant_selected"

    def test_garbage_session_tenant_gives_no_access(self, api, login, owner_a):
        login(owner_a)
        session = api.session
        session[SESSION_TENANT_KEY] = "not-a-uuid"
        session.save()

        assert error_code(api.get("/api/v1/tenant")) == "no_tenant_selected"

    def test_removing_membership_takes_effect_immediately(self, api, login, tenant_a):
        member = make_member(tenant_a, Role.ADMIN)
        login(member.user)
        assert api.get("/api/v1/tenant").status_code == 200

        from apps.core.tenancy import tenant_context

        with tenant_context(tenant_a):
            member.is_active = False
            member.save()

        assert error_code(api.get("/api/v1/tenant")) == "no_tenant_selected"

    def test_suspending_the_isp_takes_effect_immediately(self, api, login, owner_a, tenant_a):
        login(owner_a)
        tenant_a.status = Tenant.Status.SUSPENDED
        tenant_a.save()

        assert error_code(api.get("/api/v1/tenant")) == "no_tenant_selected"
