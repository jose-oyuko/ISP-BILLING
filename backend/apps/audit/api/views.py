from rest_framework import generics

from apps.accounts.permissions import Can
from apps.audit import selectors
from apps.audit.api.serializers import AuditFilterSerializer, AuditLogSerializer


class AuditLogListView(generics.ListAPIView):
    """The current ISP's audit log, newest first. Read-only: there is no way to change it.

    Filters: ?action=staff.added &actor=<user id> &object_type= &object_id= &since= &until=
    (ISO 8601 times; `until` is exclusive).
    """

    permission_classes = [Can("audit.view")]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        filters = AuditFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        return selectors.entries(**filters.validated_data)
