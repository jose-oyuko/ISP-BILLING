"""Which tenant (ISP) the current code is working for.

Usage:

    with tenant_context(tenant):        # in a request (set by middleware) or a Celery task
        Customer.objects.all()          # only this tenant's rows

    with unscoped():                    # platform-level jobs ONLY (e.g. "for every tenant...")
        Tenant.objects.all()

The database enforces the same rule with row-level security (see apps/core/rls.py), so even
raw SQL can't see another tenant's rows. With no tenant selected, nothing is visible.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

from apps.core.context import current_tenant_id, rls_bypass


def _to_uuid(tenant: Any) -> UUID:
    if isinstance(tenant, UUID):
        return tenant
    if isinstance(tenant, str):
        return UUID(tenant)
    pk = getattr(tenant, "pk", None)
    if isinstance(pk, UUID):
        return pk
    raise TypeError(f"Expected a Tenant, UUID or UUID string, got {type(tenant).__name__}")


@contextmanager
def tenant_context(tenant: Any) -> Iterator[UUID]:
    """Run the enclosed code as `tenant`. Restores the previous context afterwards."""
    tenant_id = _to_uuid(tenant)
    tenant_token = current_tenant_id.set(tenant_id)
    bypass_token = rls_bypass.set(False)  # a tenant context is always scoped
    try:
        yield tenant_id
    finally:
        rls_bypass.reset(bypass_token)
        current_tenant_id.reset(tenant_token)


@contextmanager
def unscoped() -> Iterator[None]:
    """See and change every tenant's rows.

    Only for platform-level code that genuinely works across tenants (scheduled jobs that loop
    over tenants, platform admin tools). Never use it to "fix" a missing tenant in a request.
    Every use should be easy to justify in review.
    """
    token = rls_bypass.set(True)
    try:
        yield
    finally:
        rls_bypass.reset(token)


def get_current_tenant_id() -> UUID | None:
    return current_tenant_id.get()


def is_unscoped() -> bool:
    return rls_bypass.get()


def db_settings() -> tuple[str, str]:
    """The values the database connection must hold for the current context.

    Returned as (app.tenant_id, app.bypass_rls), both strings, as PostgreSQL settings are text.
    """
    tenant_id = current_tenant_id.get()
    return (str(tenant_id) if tenant_id else "", "on" if rls_bypass.get() else "off")
