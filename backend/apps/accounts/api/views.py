from django.contrib.auth import logout
from django.db.models import OuterRef
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services, team, two_factor
from apps.accounts.api import serializers
from apps.accounts.exceptions import InvitationNotValid
from apps.accounts.models import Invitation, Membership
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
        responses={200: serializers.LoginResultSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = services.log_in(
            request, data.validated_data["email"], data.validated_data["password"]
        )
        return Response(result.as_dict())


@method_decorator(csrf_protect, name="dispatch")
class LoginCodeView(APIView):
    """Second login step for people with two-factor login: the app's code or a backup code."""

    permission_classes = [AllowAny]
    throttle_scope = "two_factor"

    @extend_schema(
        request=serializers.TwoFactorCodeSerializer,
        responses={200: serializers.LoginResultSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.TwoFactorCodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = services.verify_login_code(
            request, data.validated_data["code"], client_ip(request)
        )
        return Response(result.as_dict())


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


# --- My two-factor login ----------------------------------------------------------------------
# Open to any logged-in person, including those who must set it up before anything else.


class TwoFactorSetupView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "two_factor"

    @extend_schema(request=None, responses={200: serializers.TwoFactorSetupSerializer, **ERRORS})
    def post(self, request):
        info = two_factor.start_setup(request.user)
        return Response(
            {"secret": info.secret, "otpauth_uri": info.otpauth_uri, "qr_code": info.qr_code}
        )


class TwoFactorConfirmView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "two_factor"

    @extend_schema(
        request=serializers.TwoFactorCodeSerializer,
        responses={200: serializers.BackupCodesSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.TwoFactorCodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        codes = two_factor.confirm_setup(request.user, data.validated_data["code"])
        # This session proved the code, so it stays trusted; others must log in again.
        services.mark_two_factor_verified(request, request.user)
        return Response({"backup_codes": codes})


class BackupCodesView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "two_factor"

    @extend_schema(
        request=serializers.TwoFactorCodeSerializer,
        responses={200: serializers.BackupCodesSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.TwoFactorCodeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        codes = two_factor.regenerate_backup_codes(
            request.user, data.validated_data["code"], ip=client_ip(request)
        )
        return Response({"backup_codes": codes})


# --- Invitations (the invited person, not logged in) ------------------------------------------


@method_decorator(csrf_protect, name="dispatch")
class InvitationLookupView(APIView):
    """What an invitation link is for. POST, so the secret token stays out of URLs and logs."""

    permission_classes = [AllowAny]
    throttle_scope = "invitation"

    @extend_schema(
        request=serializers.InvitationTokenSerializer,
        responses={200: serializers.InvitationInfoSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.InvitationTokenSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invitation = team.find_invitation(data.validated_data["token"])
        if invitation is None:
            raise InvitationNotValid()
        return Response(
            {
                "tenant_name": invitation.tenant.name,
                "email": invitation.email,
                "role": invitation.role,
                "account_exists": services.find_user(invitation.email) is not None,
            }
        )


@method_decorator(csrf_protect, name="dispatch")
class InvitationAcceptView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "invitation"

    @extend_schema(request=serializers.AcceptInvitationSerializer, responses={204: None, **ERRORS})
    def post(self, request):
        data = serializers.AcceptInvitationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        team.accept(request, **data.validated_data, ip=client_ip(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- The ISP's team ---------------------------------------------------------------------------


class StaffListView(generics.ListAPIView):
    """The current ISP's staff, active and deactivated."""

    permission_classes = [Can("staff.view")]
    serializer_class = serializers.StaffMemberSerializer

    def get_queryset(self):
        return (
            Membership.objects.select_related("user")
            .annotate(two_factor_on=two_factor.enabled_for(OuterRef("user")))
            .order_by("-is_active", "user__email")
        )


class StaffMemberView(APIView):
    permission_classes = [Can("staff.manage")]

    @extend_schema(
        request=serializers.StaffChangeSerializer,
        responses={200: serializers.StaffMemberSerializer, **ERRORS, 404: ErrorSerializer},
    )
    def patch(self, request, membership_id):
        data = serializers.StaffChangeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        member = team.change_member(request.membership, membership_id, **data.validated_data)
        return Response(serializers.StaffMemberSerializer(member).data)


class StaffResetTwoFactorView(APIView):
    permission_classes = [Can("staff.manage")]

    @extend_schema(request=None, responses={204: None, **ERRORS, 404: ErrorSerializer})
    def post(self, request, membership_id):
        team.reset_member_two_factor(request.membership, membership_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationListView(generics.ListCreateAPIView):
    """Pending invitations (GET) and inviting someone (POST)."""

    permission_classes = [Can("staff.manage")]
    serializer_class = serializers.InvitationSerializer

    def get_throttles(self):
        # Sending email is limited (no mail-bombing from our domain); listing isn't.
        self.throttle_scope = "invitation_send" if self.request.method == "POST" else ""
        return super().get_throttles()

    def get_queryset(self):
        return (
            Invitation.objects.filter(
                accepted_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now()
            )
            .select_related("invited_by")
            .order_by("-created_at")
        )

    @extend_schema(
        request=serializers.InviteSerializer,
        responses={201: serializers.InvitationSerializer, **ERRORS},
    )
    def post(self, request):
        data = serializers.InviteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invitation = team.invite(request.membership, **data.validated_data)
        return Response(
            serializers.InvitationSerializer(invitation).data, status=status.HTTP_201_CREATED
        )


class InvitationActionView(APIView):
    """POST .../resend or .../revoke."""

    permission_classes = [Can("staff.manage")]
    throttle_scope = "invitation_send"
    action: str = ""

    @extend_schema(
        request=None,
        responses={200: serializers.InvitationSerializer, **ERRORS, 404: ErrorSerializer},
    )
    def post(self, request, invitation_id):
        do = team.resend if self.action == "resend" else team.revoke
        invitation = do(request.membership, invitation_id)
        return Response(serializers.InvitationSerializer(invitation).data)
