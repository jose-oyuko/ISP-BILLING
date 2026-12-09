from rest_framework.permissions import BasePermission


class IsPlatformStaff(BasePermission):
    """Our own team (User.is_staff), not ISP staff. For platform-wide settings."""

    message = "Only platform staff can do this."
    code = "platform_staff_only"

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff)
