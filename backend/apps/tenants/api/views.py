from rest_framework import generics
from rest_framework.permissions import SAFE_METHODS

from apps.accounts.permissions import Can
from apps.tenants.api.serializers import TenantSerializer


class CurrentTenantView(generics.RetrieveUpdateAPIView):
    """The ISP the user is working in. Anyone in it may view; owners and admins may edit."""

    serializer_class = TenantSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_permissions(self):
        capability = "tenant.view" if self.request.method in SAFE_METHODS else "tenant.update"
        return [Can(capability)()]

    def get_object(self):
        return self.request.membership.tenant
