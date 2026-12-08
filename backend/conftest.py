"""Fixtures shared by all tests."""

import pytest

from apps.tenants.tests.factories import TenantFactory


@pytest.fixture
def tenant_a(db):
    return TenantFactory(name="Kahawa Net", slug="kahawa")


@pytest.fixture
def tenant_b(db):
    return TenantFactory(name="Juja WiFi", slug="juja")
