import uuid

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone

from apps.core.models import TenantManager


class AuditLogIsAppendOnly(RuntimeError):
    """Audit entries are never changed or deleted (D-044). Corrections are new entries."""


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AuditLogIsAppendOnly("Audit entries can't be changed.")

    def delete(self):
        raise AuditLogIsAppendOnly("Audit entries can't be deleted.")


class AuditLog(models.Model):
    """One permanent record of who did what (decision D-063).

    Tenant-owned and protected by row-level security like a TenantModel, except that `tenant`
    may be empty for platform-level security events (e.g. a failed login for an unknown email).
    Those rows are visible only to unscoped() platform code. Not a TenantModel, because a
    TenantModel's tenant is always required.

    The database refuses UPDATE, DELETE and TRUNCATE on this table (migration 0001); the model
    and queryset refuse them too, so mistakes fail early. Write entries with services.record().
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.PROTECT, null=True, related_name="+", editable=False
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )
    action = models.CharField(max_length=64)
    object_type = models.CharField(max_length=64, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    before = models.JSONField(null=True, encoder=DjangoJSONEncoder)
    after = models.JSONField(null=True, encoder=DjangoJSONEncoder)
    details = models.JSONField(default=dict, encoder=DjangoJSONEncoder)
    ip = models.GenericIPAddressField(null=True)
    user_agent = models.CharField(max_length=255, blank=True)
    request_id = models.CharField(max_length=64, blank=True)

    objects = TenantManager.from_queryset(AuditLogQuerySet)()
    # What Django uses internally (related lookups, refresh_from_db): unscoped by the app but
    # still filtered by row-level security, and still append-only.
    base_objects = models.Manager.from_queryset(AuditLogQuerySet)()

    class Meta:
        base_manager_name = "base_objects"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["tenant", "-created_at"], name="audit_tenant_created_idx")]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action}"

    def save(self, *args, **kwargs) -> None:
        if not self._state.adding:
            raise AuditLogIsAppendOnly("Audit entries can't be changed.")
        self.created_at = timezone.now()  # the time is never the caller's to choose
        kwargs["force_insert"] = True
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditLogIsAppendOnly("Audit entries can't be deleted.")
