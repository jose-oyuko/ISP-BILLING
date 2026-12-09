"""All API routes under /api/v1/ (decision D-023)."""

from django.urls import path

from apps.accounts.api import views as accounts
from apps.audit.api import views as audit
from apps.core.api import views as core
from apps.tenants.api import views as tenants

urlpatterns = [
    path("auth/csrf", accounts.CsrfView.as_view(), name="auth-csrf"),
    path("auth/login", accounts.LoginView.as_view(), name="auth-login"),
    path("auth/login/code", accounts.LoginCodeView.as_view(), name="auth-login-code"),
    path("auth/logout", accounts.LogoutView.as_view(), name="auth-logout"),
    path("auth/me", accounts.MeView.as_view(), name="auth-me"),
    path("auth/tenant", accounts.SelectTenantView.as_view(), name="auth-select-tenant"),
    path("auth/password-reset", accounts.PasswordResetRequestView.as_view(), name="auth-reset"),
    path(
        "auth/password-reset/confirm",
        accounts.PasswordResetConfirmView.as_view(),
        name="auth-reset-confirm",
    ),
    path("auth/two-factor/setup", accounts.TwoFactorSetupView.as_view(), name="2fa-setup"),
    path("auth/two-factor/confirm", accounts.TwoFactorConfirmView.as_view(), name="2fa-confirm"),
    path(
        "auth/two-factor/backup-codes", accounts.BackupCodesView.as_view(), name="2fa-backup-codes"
    ),
    path("auth/invitation", accounts.InvitationLookupView.as_view(), name="invitation-lookup"),
    path(
        "auth/invitation/accept", accounts.InvitationAcceptView.as_view(), name="invitation-accept"
    ),
    path("branding", core.BrandingView.as_view(), name="branding"),
    path("tenant", tenants.CurrentTenantView.as_view(), name="tenant"),
    path("staff", accounts.StaffListView.as_view(), name="staff-list"),
    path("staff/invitations", accounts.InvitationListView.as_view(), name="invitation-list"),
    path(
        "staff/invitations/<uuid:invitation_id>/resend",
        accounts.InvitationActionView.as_view(action="resend"),
        name="invitation-resend",
    ),
    path(
        "staff/invitations/<uuid:invitation_id>/revoke",
        accounts.InvitationActionView.as_view(action="revoke"),
        name="invitation-revoke",
    ),
    path("staff/<uuid:membership_id>", accounts.StaffMemberView.as_view(), name="staff-member"),
    path(
        "staff/<uuid:membership_id>/reset-two-factor",
        accounts.StaffResetTwoFactorView.as_view(),
        name="staff-reset-2fa",
    ),
    path("audit", audit.AuditLogListView.as_view(), name="audit-list"),
]
