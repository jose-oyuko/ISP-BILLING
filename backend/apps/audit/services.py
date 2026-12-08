"""Writing audit entries. Call record(); never create AuditLog rows another way."""

import re
from typing import Any
from uuid import UUID

from apps.audit.models import AuditLog
from apps.core import context
from apps.core.tenancy import tenant_context, unscoped

# Values under keys containing any of these WORDS are never stored, however they get passed in.
# Whole words of snake/kebab-case keys, so "otp_code" is secret but "footprint" isn't.
_SECRET_WORDS = frozenset(
    {"password", "passwd", "secret", "token", "otp", "key", "apikey", "credential", "credentials"}
)


def _is_secret(key: Any) -> bool:
    return any(word in _SECRET_WORDS for word in re.split(r"[^a-z0-9]+", str(key).lower()))


REDACTED = "[redacted]"


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: REDACTED if _is_secret(key) else redact(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [redact(item) for item in value]
    return value


def record(
    action: str,
    *,
    tenant_id: UUID | str | None = None,
    actor: Any = None,
    object_type: str = "",
    object_id: Any = "",
    before: dict | None = None,
    after: dict | None = None,
    details: dict | None = None,
) -> AuditLog:
    """Save one audit entry, in the caller's transaction (D-063).

    The caller's IP, user agent and request ID come from the request context automatically.
    `tenant_id=None` makes a platform-level entry that no ISP can see.
    """
    entry = AuditLog(
        tenant_id=tenant_id,
        actor_id=getattr(actor, "pk", actor),
        action=action,
        object_type=object_type,
        object_id=str(object_id or ""),
        before=redact(before),
        after=redact(after),
        details=redact(details or {}),
        ip=context.client_ip.get(),
        user_agent=context.user_agent.get()[:255],
        request_id=context.request_id.get() or "",
    )
    # A platform entry has no tenant, so only unscoped() may write it (row-level security).
    with tenant_context(tenant_id) if tenant_id else unscoped():
        entry.save()
    return entry
