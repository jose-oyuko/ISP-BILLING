from rest_framework.permissions import BasePermission


class IsPlatformStaff(BasePermission):
    """Our own team (User.is_staff), not ISP staff. For platform-wide settings."""

    message = "Only platform staff can do this."
    code = "platform_staff_only"

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_staff):
            return False
        # Set by accounts' TenantMiddleware: platform staff must use two-factor login (D-067).
        if getattr(request, "two_factor_setup_required", False):
            self.message = "Set up two-factor login to continue."
            self.code = "two_factor_setup_required"
            return False
        return True
