from unittest import mock

import pytest

pytestmark = pytest.mark.django_db


def test_health_ok_when_database_and_redis_are_up(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok", "redis": "ok"}}


def test_health_503_when_redis_is_down(client):
    with mock.patch("config.views.redis.Redis.from_url", side_effect=ConnectionError("boom")):
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "checks": {"database": "ok", "redis": "error"}}


def test_health_503_when_database_is_down(client):
    with mock.patch("config.views._check_database", return_value=False):
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "error"


def test_health_never_leaks_error_details(client):
    with mock.patch(
        "config.views.redis.Redis.from_url", side_effect=ConnectionError("password=hunter2")
    ):
        response = client.get("/health")

    assert "hunter2" not in response.content.decode()


def test_health_rejects_post(client):
    assert client.post("/health").status_code == 405


def test_health_needs_no_login(client):
    # Monitors call it without credentials; it must not redirect to a login page.
    assert client.get("/health").status_code in (200, 503)
