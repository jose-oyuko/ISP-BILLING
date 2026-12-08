import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import PASSWORD, make_member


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
