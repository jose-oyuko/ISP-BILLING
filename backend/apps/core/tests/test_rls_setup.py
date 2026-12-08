"""Guards that keep tenant isolation switched on as the project grows."""

from unittest import mock

import pytest
from django.apps import apps
from django.db import connection

from apps.core.checks import check_database_role_respects_rls
from apps.core.models import TenantModel
from apps.core.rls import POLICY_NAME, enable_tenant_rls

pytestmark = pytest.mark.django_db


def test_every_tenant_model_has_row_level_security_forced_with_policy():
    """Fails if a table with a `tenant` column lacks enable_tenant_rls() in its migration.

    Covers TenantModels and tables like the audit log, whose tenant is optional.
    """
    tenant_models = [
        model
        for model in apps.get_models()
        if issubclass(model, TenantModel)
        or any(field.name == "tenant" and field.is_relation for field in model._meta.fields)
    ]
    assert tenant_models, "expected at least the test Widget model"

    problems = []
    with connection.cursor() as cursor:
        for model in tenant_models:
            table = model._meta.db_table
            cursor.execute(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = %s::regclass",
                [table],
            )
            enabled, forced = cursor.fetchone()
            cursor.execute(
                "SELECT count(*) FROM pg_policies WHERE tablename = %s AND policyname = %s",
                [table, POLICY_NAME],
            )
            (policies,) = cursor.fetchone()
            if not (enabled and forced and policies == 1):
                problems.append(f"{table}: enabled={enabled} forced={forced} policy={policies}")

    assert problems == [], "Add enable_tenant_rls(...) to the migration of: " + ", ".join(problems)


def test_app_database_role_cannot_bypass_row_level_security():
    with connection.cursor() as cursor:
        cursor.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        assert cursor.fetchone() == (False, False)


def test_system_check_passes_for_the_app_role():
    assert check_database_role_respects_rls(databases=["default"]) == []


def test_system_check_fails_for_a_superuser_role():
    fake_cursor = mock.MagicMock()
    fake_cursor.__enter__.return_value.fetchone.return_value = (True, False)
    fake_connections = {"default": mock.Mock(cursor=mock.Mock(return_value=fake_cursor))}

    with mock.patch("apps.core.checks.connections", fake_connections):
        errors = check_database_role_respects_rls(databases=["default"])

    assert [error.id for error in errors] == ["core.E001"]


def test_system_check_does_nothing_without_databases():
    assert check_database_role_respects_rls(databases=None) == []


def test_rls_helper_rejects_unsafe_table_names():
    with pytest.raises(ValueError):
        enable_tenant_rls("widgets; DROP TABLE tenants_tenant")


def test_rls_helper_forces_policy_for_table_owner():
    operation = enable_tenant_rls("app_thing")
    assert "ALTER TABLE app_thing FORCE ROW LEVEL SECURITY" in operation.sql


def test_tenant_models_have_no_unprotected_many_to_many_tables():
    """Auto-created M2M tables have no tenant_id and no RLS. Use a TenantModel `through=`."""
    unprotected = [
        f"{model.__name__}.{field.name}"
        for model in apps.get_models()
        if issubclass(model, TenantModel)
        for field in model._meta.local_many_to_many
        if not issubclass(field.remote_field.through, TenantModel)
    ]
    assert unprotected == []
