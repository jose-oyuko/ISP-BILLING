"""PostgreSQL row-level security (RLS) for tenant-owned tables (decision D-015).

Use in the migration that creates a tenant-owned table:

    from apps.core.rls import enable_tenant_rls

    operations = [
        migrations.CreateModel(name="Customer", ...),
        enable_tenant_rls("customers_customer"),
    ]

The policy lets a row through only if its tenant_id matches the connection's `app.tenant_id`,
or if `app.bypass_rls` is 'on' (set only by `unscoped()`). Both are set automatically by our
database backend (apps/core/db/base.py) from the current context. FORCE makes the policy apply
to the table owner as well, which is the role the app connects as.
"""

import re

from django.db import migrations

POLICY_NAME = "tenant_isolation"

# Fail closed: an unset or empty tenant setting matches no rows.
POLICY_CONDITION = (
    "current_setting('app.bypass_rls', true) = 'on' "
    "OR tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"
)

_SAFE_TABLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def enable_tenant_rls(table: str) -> migrations.RunSQL:
    if not _SAFE_TABLE_NAME.match(table):
        raise ValueError(f"Unexpected table name: {table!r}")
    # The table name is validated above, so building SQL from it is safe.
    return migrations.RunSQL(
        sql=[
            f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
            f"CREATE POLICY {POLICY_NAME} ON {table} "  # noqa: S608
            f"USING ({POLICY_CONDITION}) WITH CHECK ({POLICY_CONDITION})",
        ],
        reverse_sql=[
            f"DROP POLICY IF EXISTS {POLICY_NAME} ON {table}",
            f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
            f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
        ],
    )
