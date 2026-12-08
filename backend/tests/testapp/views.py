"""Test-only endpoints that raise each kind of error, to test the API error format."""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import DomainError


class AmountSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=1)


class AlreadyApplied(DomainError):
    code = "already_applied"
    status_code = 409
    message = "This payment has already been applied."


class ErrorView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, kind: str):
        if kind == "validation":
            AmountSerializer(data={"amount": 0}).is_valid(raise_exception=True)
        if kind == "non_field":
            raise exceptions.ValidationError({"non_field_errors": ["Dates overlap."]})
        if kind == "plain_validation":
            raise exceptions.ValidationError("Bad input.")
        if kind == "domain":
            raise AlreadyApplied()
        if kind == "not_found":
            raise exceptions.NotFound()
        if kind == "denied":
            raise exceptions.PermissionDenied()
        if kind == "django_404":
            raise Http404("secret internal detail")
        if kind == "django_denied":
            raise DjangoPermissionDenied("secret internal detail")
        if kind == "crash":
            raise RuntimeError("unexpected")
        return Response({"ok": True})


class LoginRequiredView(APIView):
    """Uses the project defaults: login required."""

    def get(self, request):
        return Response({"ok": True})
