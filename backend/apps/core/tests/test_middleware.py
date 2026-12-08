import uuid

import pytest
from django.http import HttpResponse
from django.test import RequestFactory

from apps.core.context import current_tenant_id, request_id, rls_bypass
from apps.core.middleware import RequestContextMiddleware


def _run(view, headers=None):
    request = RequestFactory().get("/", headers=headers or {})
    return RequestContextMiddleware(view)(request)


def test_generates_a_request_id_and_returns_it():
    response = _run(lambda request: HttpResponse())
    assert len(response["X-Request-ID"]) == 32


def test_keeps_a_valid_incoming_request_id():
    response = _run(lambda request: HttpResponse(), {"X-Request-ID": "lb-abc.123_x"})
    assert response["X-Request-ID"] == "lb-abc.123_x"


@pytest.mark.parametrize("bad", ["has spaces", "x" * 65, "<script>", "a\nb", "abc\n"])
def test_replaces_an_unsafe_incoming_request_id(bad):
    response = _run(lambda request: HttpResponse(), {"X-Request-ID": bad})
    assert response["X-Request-ID"] != bad


def test_request_id_is_available_during_the_request():
    seen = {}

    def view(request):
        seen["context"] = request_id.get()
        seen["attribute"] = request.request_id
        return HttpResponse()

    response = _run(view)
    assert seen["context"] == seen["attribute"] == response["X-Request-ID"]
    assert request_id.get() is None


def test_tenant_context_starts_empty_even_if_a_previous_one_leaked():
    seen = {}
    leaked = current_tenant_id.set(uuid.uuid4())
    try:

        def view(request):
            seen["tenant"] = current_tenant_id.get()
            return HttpResponse()

        _run(view)
    finally:
        current_tenant_id.reset(leaked)
    assert seen["tenant"] is None


def test_context_is_cleared_after_the_request_even_if_the_view_fails():
    def view(request):
        current_tenant_id.set(uuid.uuid4())  # a careless view, never resets
        rls_bypass.set(True)
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        _run(view)

    assert current_tenant_id.get() is None
    assert rls_bypass.get() is False
    assert request_id.get() is None
