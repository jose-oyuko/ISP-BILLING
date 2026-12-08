import pytest

from apps.accounts.roles import Role
from apps.accounts.tests.factories import make_member
from apps.audit.services import record

pytestmark = pytest.mark.django_db

URL = "/api/v1/audit"


@pytest.fixture
def logged_in_owner(api, login, owner_a):
    login(owner_a)
    return owner_a


@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (Role.OWNER, True),
        (Role.ADMIN, True),
        (Role.FINANCE, False),
        (Role.SUPPORT, False),
        (Role.TECHNICIAN, False),
        (Role.READ_ONLY, False),
    ],
)
def test_only_owners_and_admins_can_read_the_log(api, login, tenant_a, role, allowed):
    login(make_member(tenant_a, role).user)
    response = api.get(URL)
    assert response.status_code == (200 if allowed else 403)


def test_must_be_logged_in(api):
    assert api.get(URL).status_code == 403


def test_shows_only_this_isps_entries_newest_first(api, logged_in_owner, tenant_a, tenant_b):
    record("test.first", tenant_id=tenant_a.id)
    record("test.second", tenant_id=tenant_a.id)
    record("test.other_isp", tenant_id=tenant_b.id)
    record("test.platform")

    body = api.get(URL).json()

    actions = [row["action"] for row in body["results"]]
    assert actions == ["test.second", "test.first", "auth.login"]
    assert body["results"][-1]["actor"]["email"] == logged_in_owner.email


def test_filters(api, logged_in_owner, tenant_a):
    record("staff.added", tenant_id=tenant_a.id, object_type="membership", object_id="m1")
    record("staff.added", tenant_id=tenant_a.id, object_type="membership", object_id="m2")

    def actions(**params):
        return [row["action"] for row in api.get(URL, params).json()["results"]]

    assert actions(action="staff.added") == ["staff.added", "staff.added"]
    assert len(actions(object_id="m1")) == 1
    assert actions(object_type="user") == ["auth.login"]
    assert actions(actor=str(logged_in_owner.id)) == ["auth.login"]
    assert actions(since="2999-01-01T00:00:00Z") == []
    assert len(actions(until="2999-01-01T00:00:00Z")) == 3


def test_bad_filter_is_a_clear_400(api, logged_in_owner):
    response = api.get(URL, {"actor": "not-a-uuid", "since": "yesterday"})
    assert response.status_code == 400
    assert set(response.json()["error"]["fields"]) == {"actor", "since"}


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_the_api_cannot_change_the_log(api, logged_in_owner, method):
    assert getattr(api, method)(URL, {}, format="json").status_code == 405


def test_page_size_is_capped(api, logged_in_owner, tenant_a):
    for n in range(105):
        record(f"test.{n}", tenant_id=tenant_a.id)
    assert len(api.get(URL, {"page_size": 1000}).json()["results"]) == 100
