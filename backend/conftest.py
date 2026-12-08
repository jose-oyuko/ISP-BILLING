"""Fixtures shared by all tests."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.tests.factories import PASSWORD, make_member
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
    """login(user) -> response. Logs the API client in through the real endpoint."""

    def _login(user, password: str = PASSWORD, client: APIClient | None = None):
        return (client or api).post(
            "/api/v1/auth/login", {"email": user.email, "password": password}, format="json"
        )

    return _login
