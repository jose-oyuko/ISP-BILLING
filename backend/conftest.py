"""Fixtures shared by all tests."""

import pytest
from django.core.cache import cache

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
