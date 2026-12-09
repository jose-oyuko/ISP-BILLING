"""Fixtures shared by all tests."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.tests.factories import PASSWORD, make_member, next_code
from apps.tenants.tests.factories import TenantFactory


@pytest.fixture
def tenant_a(db):
    return TenantFactory(name="Kahawa Net", slug="kahawa")


@pytest.fixture
def tenant_b(db):
    return TenantFactory(name="Juja WiFi", slug="juja")


@pytest.fixture(autouse=True)
def _clear_cache():
    """Rate limits and lockout counters live in the cache; start every test clean."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def owner_a(tenant_a):
    return make_member(tenant_a).user


@pytest.fixture
def login(api):
    """login(user) -> response. Logs the API client in through the real endpoints, sending a
    two-factor code too when the user has it on. The response is the last step's."""

    def _login(user, password: str = PASSWORD, client: APIClient | None = None):
        client = client or api
        response = client.post(
            "/api/v1/auth/login", {"email": user.email, "password": password}, format="json"
        )
        if response.status_code == 200 and response.json()["next_step"] == "two_factor":
            response = client.post(
                "/api/v1/auth/login/code", {"code": next_code(user)}, format="json"
            )
        return response

    return _login
