"""Creating ISPs and editing their profile. Every change is announced for the audit log."""

from typing import Any

from django.db import transaction

from apps.tenants import events
from apps.tenants.models import Tenant

PROFILE_FIELDS = (
    "name",
    "kra_pin",
    "ca_licence_category",
    "ca_licence_number",
    "support_phone",
    "support_email",
    "address",
)


def profile_snapshot(tenant: Tenant) -> dict[str, Any]:
    return {"slug": tenant.slug, "status": tenant.status} | {
        field: getattr(tenant, field) for field in PROFILE_FIELDS
    }


@transaction.atomic
def create_tenant(*, name: str, slug: str, actor=None) -> Tenant:
    tenant = Tenant(name=name, slug=slug, status=Tenant.Status.ACTIVE)
    tenant.full_clean()
    tenant.save()
    events.tenant_created.send(
        sender=Tenant, tenant=tenant, actor=actor, after=profile_snapshot(tenant)
    )
    return tenant


@transaction.atomic
def update_profile(tenant: Tenant, changes: dict[str, Any], actor=None) -> Tenant:
    """Apply already-validated profile changes. Only real changes are saved and audited."""
    unknown = set(changes) - set(PROFILE_FIELDS)
    if unknown:
        raise ValueError(f"Not editable: {sorted(unknown)}")

    before = {field: getattr(tenant, field) for field in changes}
    for field, value in changes.items():
        setattr(tenant, field, value)
    tenant.save()

    after = {field: getattr(tenant, field) for field in changes}  # after save() normalising
    changed = [field for field in changes if before[field] != after[field]]
    if changed:
        events.tenant_updated.send(
            sender=Tenant,
            tenant=tenant,
            actor=actor,
            before={field: before[field] for field in changed},
            after={field: after[field] for field in changed},
        )
    return tenant
