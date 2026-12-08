"""System checks: refuse to run with a database role that would silently skip row-level security.

PostgreSQL superusers and roles with BYPASSRLS ignore every RLS policy, which would switch off
tenant isolation without any visible error. `migrate` runs this check automatically; it can
also be run with `python manage.py check --database default`.
"""

from django.core.checks import Error, Tags, register
from django.db import connections


@register(Tags.database)
def check_database_role_respects_rls(app_configs=None, databases=None, **kwargs):
    errors = []
    for alias in databases or []:
        with connections[alias].cursor() as cursor:
            cursor.execute(
                "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"
            )
            is_superuser, bypasses_rls = cursor.fetchone()
        if is_superuser or bypasses_rls:
            errors.append(
                Error(
                    f"Database '{alias}' is used with a role that bypasses row-level security.",
                    hint="Connect as the restricted app role (NOSUPERUSER NOBYPASSRLS), "
                    "see infra/postgres/init/.",
                    id="core.E001",
                )
            )
    return errors
