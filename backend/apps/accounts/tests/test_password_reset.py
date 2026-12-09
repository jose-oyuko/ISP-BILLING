import re
from unittest import mock

import pytest
from django.conf import settings
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts import lockout
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

NEW_PASSWORD = "Brand-New-Secret-42"


def request_reset(api, email):
    return api.post("/api/v1/auth/password-reset", {"email": email}, format="json")


def link_parts() -> dict:
    body = mail.outbox[-1].body
    match = re.search(r"reset-password\?uid=(?P<uid>[^&\s]+)&token=(?P<token>\S+)", body)
    return match.groupdict()


def confirm(api, uid, token, password=NEW_PASSWORD):
    return api.post(
        "/api/v1/auth/password-reset/confirm",
        {"uid": uid, "token": token, "new_password": password},
        format="json",
    )


def test_existing_account_gets_an_email_with_a_link(api, owner_a):
    response = request_reset(api, owner_a.email)

    assert response.status_code == 202
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [owner_a.email]
    assert f"{settings.FRONTEND_URL}/reset-password?uid=" in mail.outbox[0].body


def test_unknown_email_gets_the_same_answer_and_no_email(api, owner_a):
    known = request_reset(api, owner_a.email)
    unknown = request_reset(api, "ghost@example.com")

    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert len(mail.outbox) == 1


def test_new_password_works_and_old_sessions_end(api, login, owner_a):
    other_device = APIClient()
    login(owner_a, client=other_device)
    request_reset(api, owner_a.email)

    assert confirm(api, **link_parts()).status_code == 204

    assert other_device.get("/api/v1/auth/me").status_code == 403  # logged out everywhere
    assert login(owner_a, password=NEW_PASSWORD).status_code == 200


def test_link_works_only_once(api, owner_a):
    request_reset(api, owner_a.email)
    parts = link_parts()
    confirm(api, **parts)

    response = confirm(api, **parts, password="Another-Secret-77")

    assert response.json()["error"]["code"] == "invalid_reset_link"


@pytest.mark.parametrize("uid", ["garbage", "", "MTIz"])
def test_bad_uid_is_rejected(api, owner_a, uid):
    request_reset(api, owner_a.email)
    response = confirm(api, uid or "x", link_parts()["token"])
    assert response.json()["error"]["code"] == "invalid_reset_link"


def test_bad_token_is_rejected(api, owner_a):
    request_reset(api, owner_a.email)
    response = confirm(api, link_parts()["uid"], "abc-123")
    assert response.json()["error"]["code"] == "invalid_reset_link"


def test_weak_password_is_rejected_with_field_errors(api, owner_a):
    request_reset(api, owner_a.email)
    response = confirm(api, **link_parts(), password="password")

    assert response.status_code == 400
    assert "new_password" in response.json()["error"]["fields"]


def test_reset_unlocks_a_locked_account_on_this_device(api, login, owner_a):
    for _ in range(5):
        login(owner_a, password="wrong")
    assert lockout.is_locked(owner_a.email, "127.0.0.1")

    request_reset(api, owner_a.email)
    confirm(api, **link_parts())

    assert not lockout.is_locked(owner_a.email, "127.0.0.1")
    assert login(owner_a, password=NEW_PASSWORD).status_code == 200


def test_inactive_user_gets_no_email(api):
    user = UserFactory(is_active=False)
    request_reset(api, user.email)
    assert mail.outbox == []


def test_reset_requests_are_throttled(api):
    for n in range(5):
        request_reset(api, f"u{n}@example.com")
    assert request_reset(api, "u9@example.com").status_code == 429


def test_email_queue_failure_is_not_revealed(api, owner_a):
    with mock.patch(
        "apps.accounts.services.send_password_reset_email.delay", side_effect=OSError("down")
    ):
        response = request_reset(api, owner_a.email)
    assert response.status_code == 202


def test_user_deactivated_before_email_is_sent_gets_nothing(owner_a):
    from apps.accounts.tasks import send_password_reset_email

    owner_a.is_active = False
    owner_a.save()
    send_password_reset_email(str(owner_a.pk))
    assert mail.outbox == []


class TestCsrf:
    def test_reset_request_needs_csrf_token(self, owner_a):
        client = APIClient(enforce_csrf_checks=True)
        assert request_reset(client, owner_a.email).status_code == 403

    def test_reset_confirm_needs_csrf_token(self, api, owner_a):
        request_reset(api, owner_a.email)
        client = APIClient(enforce_csrf_checks=True)
        assert confirm(client, **link_parts()).status_code == 403
