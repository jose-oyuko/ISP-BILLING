"""Reading the audit log. Always within the current tenant (manager + row-level security)."""

from datetime import datetime
from uuid import UUID

from django.db.models import QuerySet

from apps.audit.models import AuditLog


def entries(
    *,
    action: str = "",
    actor: UUID | None = None,
    object_type: str = "",
    object_id: str = "",
    since: datetime | None = None,
    until: datetime | None = None,
) -> QuerySet[AuditLog]:
    queryset = AuditLog.objects.select_related("actor").order_by("-created_at", "-id")
    if action:
        queryset = queryset.filter(action=action)
    if actor:
        queryset = queryset.filter(actor_id=actor)
    if object_type:
        queryset = queryset.filter(object_type=object_type)
    if object_id:
        queryset = queryset.filter(object_id=object_id)
    if since:
        queryset = queryset.filter(created_at__gte=since)
    if until:
        queryset = queryset.filter(created_at__lt=until)
    return queryset
