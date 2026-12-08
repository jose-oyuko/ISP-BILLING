"""Standard API error format (decision D-023), default-deny permissions and pagination."""

import pytest
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from apps.core.api.pagination import StandardPagination

pytestmark = pytest.mark.urls("tests.testapp.urls")


def _error(client, kind):
    response = client.get(f"/test/errors/{kind}")
    return response.status_code, response.json()["error"]


@pytest.mark.django_db
class TestErrorFormat:
    def test_field_validation_error(self, client):
        status, error = _error(client, "validation")
        assert status == 400
        assert error["code"] == "invalid"
        assert error["message"] == "Some fields are invalid."
        assert list(error["fields"]) == ["amount"]

    def test_non_field_validation_error_becomes_the_message(self, client):
        status, error = _error(client, "non_field")
        assert (status, error["message"], error["fields"]) == (400, "Dates overlap.", {})

    def test_plain_validation_error(self, client):
        status, error = _error(client, "plain_validation")
        assert (status, error["message"]) == (400, "Bad input.")

    def test_domain_error_uses_its_own_code_and_status(self, client):
        status, error = _error(client, "domain")
        assert status == 409
        assert error == {
            "code": "already_applied",
            "message": "This payment has already been applied.",
            "fields": {},
        }

    def test_not_found(self, client):
        status, error = _error(client, "not_found")
        assert (status, error["code"]) == (404, "not_found")

    def test_permission_denied(self, client):
        status, error = _error(client, "denied")
        assert (status, error["code"]) == (403, "permission_denied")

    def test_django_http404_uses_standard_format(self, client):
        status, error = _error(client, "django_404")
        assert (status, error["code"]) == (404, "not_found")
        assert "secret" not in error["message"]

    def test_django_permission_denied_uses_standard_format(self, client):
        status, error = _error(client, "django_denied")
        assert (status, error["code"]) == (403, "permission_denied")
        assert "secret" not in error["message"]

    def test_unexpected_errors_are_not_swallowed(self, client):
        with pytest.raises(RuntimeError):
            client.get("/test/errors/crash")


@pytest.mark.django_db
def test_api_requires_login_by_default(client):
    response = client.get("/test/login-required")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_authenticated"


def _paginate(query: str):
    paginator = StandardPagination()
    request = Request(APIRequestFactory().get(f"/items{query}"))
    page = paginator.paginate_queryset(list(range(250)), request)
    return page, paginator


def test_pagination_defaults_to_25():
    page, paginator = _paginate("")
    assert len(page) == 25
    assert paginator.page.paginator.count == 250


def test_pagination_page_size_can_be_chosen():
    page, _ = _paginate("?page_size=50&page=2")
    assert page[0] == 50 and len(page) == 50


def test_pagination_page_size_is_capped_at_100():
    page, _ = _paginate("?page_size=1000")
    assert len(page) == 100
