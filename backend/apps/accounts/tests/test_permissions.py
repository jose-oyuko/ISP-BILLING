"""Every role against every endpoint, and tenant isolation through the real API."""

import pytest

from apps.accounts.permissions import Can
from apps.accounts.roles import CAPABILITIES, Role, capabilities_for
from apps.accounts.tests.factories import make_member

pytestmark = pytest.mark.django_db

MANAGERS = {Role.OWNER, Role.ADMIN}


@pytest.fixture
def as_role(api, login, tenant_a):
    def _as(role):
        login(make_member(tenant_a, role).user)
        return api

    return _as


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_view_the_isp_profile(as_role, role):
    assert as_role(role).get("/api/v1/tenant").status_code == 200


@pytest.mark.parametrize("role", list(Role))
def test_only_owner_and_admin_can_edit_the_isp_profile(as_role, role):
    response = as_role(role).patch("/api/v1/tenant", {"address": "Kahawa West"}, format="json")
    if role in MANAGERS:
        assert response.status_code == 200
        assert response.json()["address"] == "Kahawa West"
    else:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "role_not_allowed"


@pytest.mark.parametrize("role", list(Role))
def test_only_owner_and_admin_can_see_staff(as_role, role):
    expected = 200 if role in MANAGERS else 403
    assert as_role(role).get("/api/v1/staff").status_code == expected


def test_unauthenticated_requests_are_refused(api):
    for path in ["/api/v1/tenant", "/api/v1/staff"]:
        response = api.get(path)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "not_authenticated"


def test_staff_list_shows_only_this_isps_people(api, login, tenant_a, tenant_b):
    owner = make_member(tenant_a, Role.OWNER)
    make_member(tenant_a, Role.TECHNICIAN)
    outsider = make_member(tenant_b, Role.OWNER)
    login(owner.user)

    emails = [row["email"] for row in api.get("/api/v1/staff").json()["results"]]

    assert len(emails) == 2
    assert outsider.user.email not in emails


def test_profile_is_always_the_users_own_isp(api, login, tenant_a, tenant_b):
    login(make_member(tenant_b, Role.OWNER).user)
    assert api.get("/api/v1/tenant").json()["id"] == str(tenant_b.id)


class TestProfileEditing:
    def test_slug_and_status_cannot_be_changed(self, as_role, tenant_a):
        api = as_role(Role.OWNER)
        body = api.patch(
            "/api/v1/tenant", {"slug": "hijack", "status": "active"}, format="json"
        ).json()
        assert body["slug"] == "kahawa"
        tenant_a.refresh_from_db()
        assert tenant_a.slug == "kahawa"

    def test_kra_pin_is_validated_and_uppercased(self, as_role):
        api = as_role(Role.OWNER)
        bad = api.patch("/api/v1/tenant", {"kra_pin": "123"}, format="json")
        good = api.patch("/api/v1/tenant", {"kra_pin": "p051234567x"}, format="json")

        assert "kra_pin" in bad.json()["error"]["fields"]
        assert good.json()["kra_pin"] == "P051234567X"

    def test_support_phone_is_normalised(self, as_role):
        api = as_role(Role.OWNER)
        body = api.patch("/api/v1/tenant", {"support_phone": "0712 345 678"}, format="json").json()
        assert body["support_phone"] == "254712345678"

    def test_invalid_support_phone_is_rejected(self, as_role):
        api = as_role(Role.OWNER)
        response = api.patch("/api/v1/tenant", {"support_phone": "12345"}, format="json")
        assert "support_phone" in response.json()["error"]["fields"]

    def test_put_is_not_allowed(self, as_role):
        assert as_role(Role.OWNER).put("/api/v1/tenant", {}, format="json").status_code == 405


def test_unknown_capability_fails_at_startup():
    with pytest.raises(ValueError):
        Can("tenant.delete_everything")


def test_capabilities_reference_only_real_roles():
    for roles in CAPABILITIES.values():
        assert roles <= set(Role)


def test_capabilities_for_a_role():
    assert capabilities_for(Role.READ_ONLY) == ["tenant.view"]
