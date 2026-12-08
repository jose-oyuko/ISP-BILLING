"""One error shape for the whole API (decision D-023):

    {"error": {"code": "invalid", "message": "Some fields are invalid.",
               "fields": {"phone": ["Enter a valid Kenyan mobile number."]}}}

The frontend can always read `error.message` for people and `error.code` for logic.
Unexpected exceptions are not handled here: they become a 500 and go to error tracking.
"""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from apps.core.exceptions import DomainError


def _error(code: str, message: str, fields: dict | None, http_status: int) -> Response:
    return Response(
        {"error": {"code": code, "message": message, "fields": fields or {}}},
        status=http_status,
    )


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def api_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return _error(exc.code, exc.message, exc.fields, exc.status_code)

    # Django's own errors carry internal messages; replace them with DRF's generic ones.
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        detail = exc.detail
        if isinstance(detail, dict):
            fields = {name: _as_list(errors) for name, errors in detail.items()}
            non_field = fields.pop("non_field_errors", None)
            message = non_field[0] if non_field else "Some fields are invalid."
        else:
            fields = {}
            message = _as_list(detail)[0]
        return _error("invalid", message, fields, status.HTTP_400_BAD_REQUEST)

    codes = exc.get_codes() if isinstance(exc, exceptions.APIException) else "error"
    code = codes if isinstance(codes, str) else "error"
    message = str(getattr(exc, "detail", "")) or "Something went wrong."
    response.data = {"error": {"code": code, "message": message, "fields": {}}}
    return response
