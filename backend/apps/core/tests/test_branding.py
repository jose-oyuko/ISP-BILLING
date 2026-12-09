import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.tests.factories import UserFactory
from apps.audit.models import AuditLog
from apps.core.models import PlatformSettings
from apps.core.tenancy import unscoped

pytestmark = pytest.mark.django_db

URL = "/api/v1/branding"


@pytest.fixture
def staff(api, login):
    user = UserFactory(is_staff=True)
    login(user)
    return user


def test_anyone_can_read_the_product_name(api):
    assert api.get(URL).json() == {"product_name": PlatformSettings.DEFAULT_PRODUCT_NAME}


def test_platform_staff_can_rename_and_it_is_audited(api, staff):
    response = api.patch(URL, {"product_name": "  Lipa WiFi "}, format="json")

    assert response.json() == {"product_name": "Lipa WiFi"}
    assert APIClient().get(URL).json() == {"product_name": "Lipa WiFi"}
    with unscoped():
        entry = AuditLog.objects.get(action="platform.settings_updated")
    assert entry.tenant_id is None and entry.actor == staff
    assert entry.before == {"product_name": "ISP Billing"}
    assert entry.after == {"product_name": "Lipa WiFi"}


def test_isp_owners_cannot_rename_the_product(api, login, owner_a):
    login(owner_a)
    response = api.patch(URL, {"product_name": "Mine"}, format="json")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "platform_staff_only"


def test_must_be_logged_in_to_rename(api):
    assert api.patch(URL, {"product_name": "X"}, format="json").status_code == 403


@pytest.mark.parametrize("name", ["", "   ", "x" * 61])
def test_name_must_be_sensible(api, staff, name):
    assert api.patch(URL, {"product_name": name}, format="json").status_code == 400


def test_renaming_needs_a_csrf_token(staff):
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(staff)
    assert client.patch(URL, {"product_name": "X"}, format="json").status_code == 403


def test_no_change_is_not_audited(api, staff):
    api.patch(URL, {"product_name": "ISP Billing"}, format="json")
    with unscoped():
        assert not AuditLog.objects.filter(action="platform.settings_updated").exists()


def test_reset_email_uses_the_product_name(api, staff, owner_a):
    api.patch(URL, {"product_name": "Lipa WiFi"}, format="json")
    api.post("/api/v1/auth/password-reset", {"email": owner_a.email}, format="json")
    assert mail.outbox[-1].subject == "Set your Lipa WiFi password"


def test_session_says_who_is_platform_staff(api, staff):
    assert api.get("/api/v1/auth/me").json()["user"]["is_platform_staff"] is True


@pytest.mark.parametrize(
    "name",
    [
        "Lipa\nBcc: x@example.com",
        "Lipa\r\nWiFi",
        "Tab\there",
        "Evil\u202etxt.exe",
        "Zero\u200bwidth",
    ],
)
def test_names_must_be_plain_text_on_one_line(api, staff, name):
    response = api.patch(URL, {"product_name": name}, format="json")
    assert response.status_code == 400
    assert "product_name" in response.json()["error"]["fields"]


def test_names_in_other_languages_are_fine(api, staff):
    assert api.patch(URL, {"product_name": "Mtandao Bora — Café"}, format="json").status_code == 200


def test_reading_the_name_never_writes(django_assert_num_queries, api):
    with django_assert_num_queries(1):
        api.get(URL)


def test_missing_row_falls_back_to_the_default(api):
    PlatformSettings.objects.all().delete()
    assert api.get(URL).json() == {"product_name": "ISP Billing"}


def test_schema_is_not_served_in_production(api):
    assert api.get("/api/schema/").status_code == 404
