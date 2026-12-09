"""Base classes for every model in the project."""

import uuid

from django.db import models

from apps.core.exceptions import CrossTenantWrite, NoTenantSelected
from apps.core.tenancy import get_current_tenant_id, is_unscoped
from apps.core.validators import validate_plain_text


class BaseModel(models.Model):
    """UUID primary key and timestamps (decision D-016)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantManager(models.Manager):
    """Returns only the current tenant's rows, and fails loudly if no tenant is selected.

    The database's row-level security enforces the same rule; this manager makes mistakes
    visible as errors instead of silently empty results.
    """

    def get_queryset(self) -> models.QuerySet:
        queryset = super().get_queryset()
        if is_unscoped():
            return queryset
        tenant_id = get_current_tenant_id()
        if tenant_id is None:
            raise NoTenantSelected(
                f"{self.model.__name__} is tenant-owned: select a tenant with tenant_context()."
            )
        return queryset.filter(tenant_id=tenant_id)


class TenantModel(BaseModel):
    """Base for every table that belongs to one ISP.

    Checklist for a new tenant model (enforced by tests in apps/core/tests):
    1. Inherit from TenantModel.
    2. In the same migration that creates the table, add
       `enable_tenant_rls("<app>_<model>")` from apps.core.rls.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="+",
        editable=False,
    )

    objects = TenantManager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs) -> None:
        current = get_current_tenant_id()
        if self.tenant_id is None:
            if current is None:
                raise NoTenantSelected(
                    f"Cannot save {type(self).__name__} without a tenant: use tenant_context()."
                )
            self.tenant_id = current
        elif current is not None and self.tenant_id != current:
            raise CrossTenantWrite(
                f"{type(self).__name__} belongs to another tenant than the current one."
            )
        super().save(*args, **kwargs)


class PlatformSettings(models.Model):
    """Settings for the whole platform, edited by our own staff (decision D-064).

    A single row (id 1). Not tenant-owned: every ISP and the login page see the same values.
    Read and change it through apps.core.branding, which audits every change.
    """

    DEFAULT_PRODUCT_NAME = "ISP Billing"

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    product_name = models.CharField(
        max_length=60, default=DEFAULT_PRODUCT_NAME, validators=[validate_plain_text]
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "platform settings"
        constraints = [models.CheckConstraint(condition=models.Q(id=1), name="core_single_row")]

    def __str__(self) -> str:
        return self.product_name
