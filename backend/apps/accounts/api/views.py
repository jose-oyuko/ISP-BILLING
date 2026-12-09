from django.contrib.auth import logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.api import serializers
from apps.accounts.models import Membership
from apps.accounts.permissions import Can
from apps.core.api.serializers import ErrorSerializer
from apps.core.http import client_ip

ERRORS = {400: ErrorSerializer, 403: ErrorSerializer, 429: ErrorSerializer}


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Sets the CSRF cookie. The dashboard calls this once before logging in."""

    permission_classes = [AllowAny]

    @extend_schema(responses=serializers.CsrfSerializer)
    def get(self, request):
        return Response({"csrf_token": get_token(request)})


# Unauthenticated endpoints still need CSRF checks (DRF only enforces CSRF for logged-in
# users), otherwise another site could log a victim into an attacker's account.
@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "login"

    @extend_schema(
        request=serializers.LoginSerializer,
        responses={200: serializers.SessionSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        info = services.log_in(
            request, data.validated_data["email"], data.validated_data["password"]
        )
        return Response(info.as_dict())


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None, 403: ErrorSerializer})
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: serializers.SessionSerializer, 403: ErrorSerializer})
    def get(self, request):
        return Response(services.describe_session(request.user, request.membership).as_dict())


class SelectTenantView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=serializers.SelectTenantSerializer,
        responses={200: serializers.SessionSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.SelectTenantSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        info = services.select_tenant(request, request.user, data.validated_data["tenant_id"])
        return Response(info.as_dict())


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    @extend_schema(
        request=serializers.PasswordResetRequestSerializer,
        responses={202: serializers.DetailSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.PasswordResetRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.request_password_reset(data.validated_data["email"])
        # Same answer whether or not the account exists.
        return Response(
            {"detail": "If that email has an account, a reset link is on its way."},
            status=status.HTTP_202_ACCEPTED,
        )


@method_decorator(csrf_protect, name="dispatch")
class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    @extend_schema(
        request=serializers.PasswordResetConfirmSerializer, responses={204: None, **ERRORS}
    )
    def post(self, request):
        data = serializers.PasswordResetConfirmSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.confirm_password_reset(**data.validated_data, ip=client_ip(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffListView(generics.ListAPIView):
    """The current ISP's staff. Managing staff comes in phase 0.6."""

    permission_classes = [Can("staff.view")]
    serializer_class = serializers.StaffMemberSerializer

    def get_queryset(self):
        return Membership.objects.select_related("user").order_by("user__email")
