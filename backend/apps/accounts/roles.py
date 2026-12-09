"""Staff roles and what each may do (decision D-025).

Endpoints check a named capability ("tenant.update"), never a role directly, so changing who
may do what is a one-line edit here. Each later phase adds the capabilities it needs.
"""

from django.db import models


class Role(models.TextChoices):
    OWNER = "owner", "Owner"
    ADMIN = "admin", "Admin"
    FINANCE = "finance", "Finance"
    SUPPORT = "support", "Support"
    TECHNICIAN = "technician", "Technician"
    READ_ONLY = "read_only", "Read-only"


ALL_ROLES = frozenset(Role)
MANAGERS = frozenset({Role.OWNER, Role.ADMIN})

# These roles must use two-factor login (D-024, D-067). Platform staff must too.
TWO_FACTOR_ROLES = MANAGERS

CAPABILITIES: dict[str, frozenset[Role]] = {
    "tenant.view": ALL_ROLES,
    "tenant.update": MANAGERS,
    "staff.view": MANAGERS,
    "audit.view": MANAGERS,
    "staff.manage": MANAGERS,
}


def role_can(role: str, capability: str) -> bool:
    return role in CAPABILITIES[capability]


def capabilities_for(role: str) -> list[str]:
    return sorted(name for name, roles in CAPABILITIES.items() if role in roles)
