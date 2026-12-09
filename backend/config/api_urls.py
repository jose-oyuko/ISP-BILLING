"""All API routes under /api/v1/ (decision D-023)."""

from django.urls import path

from apps.accounts.api import views as accounts
from apps.audit.api import views as audit
from apps.core.api import views as core
from apps.tenants.api import views as tenants

urlpatterns = [
    path("auth/csrf", accounts.CsrfView.as_view(), name="auth-csrf"),
    path("auth/login", accounts.LoginView.as_view(), name="auth-login"),
    path("auth/logout", accounts.LogoutView.as_view(), name="auth-logout"),
    path("auth/me", accounts.MeView.as_view(), name="auth-me"),
    path("auth/tenant", accounts.SelectTenantView.as_view(), name="auth-select-tenant"),
    path("auth/password-reset", accounts.PasswordResetRequestView.as_view(), name="auth-reset"),
    path(
        "auth/password-reset/confirm",
        accounts.PasswordResetConfirmView.as_view(),
        name="auth-reset-confirm",
    ),
    path("branding", core.BrandingView.as_view(), name="branding"),
    path("tenant", tenants.CurrentTenantView.as_view(), name="tenant"),
    path("staff", accounts.StaffListView.as_view(), name="staff-list"),
    path("audit", audit.AuditLogListView.as_view(), name="audit-list"),
]
