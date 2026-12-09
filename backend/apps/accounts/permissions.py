"""API permissions. Every tenant endpoint uses Can("<capability>") (see roles.py).

class TenantView(APIView):
    permission_classes = [Can("tenant.view")]
"""

from rest_framework.permissions import BasePermission

from apps.accounts.roles import CAPABILITIES


class IsTenantMember(BasePermission):
    """Logged in, and working in an ISP they currently belong to."""

    message = "Select an ISP to continue."
    code = "no_tenant_selected"

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated and getattr(request, "membership", None)):
            return False
        if getattr(request, "two_factor_setup_required", False):
            self.message = "Set up two-factor login to continue."
            self.code = "two_factor_setup_required"
            return False
        return True


def Can(capability: str) -> type[BasePermission]:  # noqa: N802 (reads like a class in views)
    """Permission class allowing members whose role has `capability`."""
    if capability not in CAPABILITIES:
        raise ValueError(f"Unknown capability: {capability!r}")

    class _Can(IsTenantMember):
        def has_permission(self, request, view) -> bool:
            if not super().has_permission(request, view):
                return False
            if request.membership.can(capability):
                return True
            self.message = "Your role doesn't allow this action."
            self.code = "role_not_allowed"
            return False

    _Can.__name__ = _Can.__qualname__ = f"Can({capability})"
    return _Can
