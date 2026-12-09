import pytest

from apps.audit.models import AuditLog
from apps.audit.services import REDACTED, record, redact
from apps.core.tenancy import unscoped

pytestmark = pytest.mark.django_db


def test_secrets_are_never_stored_however_deeply_nested():
    data = {
        "name": "Kahawa",
        "password": "hunter2",
        "nested": {"API_KEY": "k", "list": [{"otp_code": "123456"}, "plain"]},
        "access_token": "t",
        "kra_pin": "P051234567X",  # a tax number, not a secret
        "footprint": "a",  # contains "otp", but isn't one
        "secretary": "b",
        "tokenizer_mode": "c",
    }
    assert redact(data) == {
        "name": "Kahawa",
        "password": REDACTED,
        "nested": {"API_KEY": REDACTED, "list": [{"otp_code": REDACTED}, "plain"]},
        "access_token": REDACTED,
        "kra_pin": "P051234567X",
        "footprint": "a",
        "secretary": "b",
        "tokenizer_mode": "c",
    }


def test_record_redacts_before_after_and_details(tenant_a):
    entry = record(
        "test.x",
        tenant_id=tenant_a.id,
        before={"secret": "a"},
        after={"password": "b"},
        details={"token": "c"},
    )
    assert (entry.before, entry.after, entry.details) == (
        {"secret": REDACTED},
        {"password": REDACTED},
        {"token": REDACTED},
    )


def test_outside_a_request_there_is_no_ip_or_user_agent():
    entry = record("test.from_a_task")
    with unscoped():
        stored = AuditLog.objects.get(pk=entry.pk)
    assert (stored.ip, stored.user_agent, stored.request_id) == (None, "", "")


def test_a_request_fills_in_ip_user_agent_and_request_id(api, tenant_a):
    from apps.accounts.tests.factories import make_member

    owner_a = make_member(tenant_a, two_factor=False).user  # one-step login
    response = api.post(
        "/api/v1/auth/login",
        {"email": owner_a.email, "password": "Correct-Horse-Battery-9"},
        format="json",
        REMOTE_ADDR="41.90.1.2",
        HTTP_USER_AGENT="Mozilla/5.0 " + "x" * 400,
        HTTP_X_REQUEST_ID="req-123",
    )
    assert response.status_code == 200

    with unscoped():
        entry = AuditLog.objects.get(action="auth.login")
    assert entry.ip == "41.90.1.2"
    assert entry.user_agent.startswith("Mozilla/5.0") and len(entry.user_agent) == 255
    assert entry.request_id == "req-123"


def test_junk_forwarded_for_header_cannot_break_auditing(api, owner_a, settings):
    """A misconfigured proxy count would pass a client-written header through. It must not
    turn audited actions into errors (which would also hide failed logins)."""
    settings.NUM_PROXIES = 1
    response = api.post(
        "/api/v1/auth/login",
        {"email": owner_a.email, "password": "wrong"},
        format="json",
        REMOTE_ADDR="10.0.0.5",
        HTTP_X_FORWARDED_FOR="not-an-ip",
    )
    assert response.status_code == 400
    with unscoped():
        assert AuditLog.objects.get(action="auth.login_failed").ip == "10.0.0.5"
