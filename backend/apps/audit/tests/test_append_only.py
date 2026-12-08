"""The audit log can be added to, never changed: by the app, and by the database itself."""

import pytest
from django.db import DatabaseError, connection, transaction

from apps.audit.models import AuditLog, AuditLogIsAppendOnly
from apps.audit.services import record
from apps.core.exceptions import NoTenantSelected
from apps.core.tenancy import tenant_context, unscoped

pytestmark = pytest.mark.django_db


@pytest.fixture
def entry(tenant_a):
    return record("test.something", tenant_id=tenant_a.id, after={"x": 1})


class TestTheAppRefuses:
    def test_saving_an_existing_entry(self, entry):
        entry.action = "test.rewritten"
        with pytest.raises(AuditLogIsAppendOnly):
            entry.save()

    def test_deleting_an_entry(self, entry):
        with pytest.raises(AuditLogIsAppendOnly):
            entry.delete()

    def test_bulk_update_and_delete(self, entry, tenant_a):
        with tenant_context(tenant_a):
            with pytest.raises(AuditLogIsAppendOnly):
                AuditLog.objects.all().update(action="test.rewritten")
            with pytest.raises(AuditLogIsAppendOnly):
                AuditLog.objects.all().delete()


class TestTheDatabaseRefuses:
    """Raw SQL skips the app's guards; the triggers still stop it. unscoped() makes the rows
    visible, so these really reach the rows instead of being filtered out by RLS."""

    @pytest.mark.parametrize(
        "sql",
        [
            "UPDATE audit_auditlog SET action = 'test.rewritten'",
            "UPDATE audit_auditlog SET after = '{}'::jsonb",
            "DELETE FROM audit_auditlog",
            "TRUNCATE audit_auditlog",
        ],
    )
    def test_raw_sql(self, entry, sql):
        with (
            unscoped(),
            pytest.raises(DatabaseError),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute(sql)

        with unscoped():
            assert AuditLog.objects.get(pk=entry.pk).action == "test.something"

    def test_an_empty_log_may_be_emptied_and_rls_stays_on(self, tenant_a, tenant_b):
        """Nothing is lost (Django's test runner needs this after real-transaction tests), and
        the guard switches RLS off for its own check only."""
        with tenant_context(tenant_a), connection.cursor() as cursor:
            cursor.execute("TRUNCATE audit_auditlog")
            cursor.execute("SELECT current_setting('app.bypass_rls', true)")
            assert cursor.fetchone()[0] == "off"

        record("test.b", tenant_id=tenant_b.id)
        with tenant_context(tenant_a):
            assert AuditLog.objects.count() == 0

    def test_deleting_the_tenant_is_blocked_by_its_audit_entries(self, entry, tenant_a):
        with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")  # Django defers FK checks
            cursor.execute("DELETE FROM tenants_tenant WHERE id = %s", [tenant_a.id])

    def test_truncating_tenants_cannot_cascade_into_the_log(self, entry):
        with (
            unscoped(),
            pytest.raises(DatabaseError),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute("TRUNCATE tenants_tenant CASCADE")

    def test_deleting_a_person_with_entries_is_blocked(self, tenant_a):
        from apps.accounts.tests.factories import UserFactory

        user = UserFactory()
        record("test.x", tenant_id=tenant_a.id, actor=user)
        with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("DELETE FROM accounts_user WHERE id = %s", [user.id])

    def test_djangos_internal_manager_is_append_only_too(self, entry):
        with pytest.raises(AuditLogIsAppendOnly):
            AuditLog._base_manager.all().update(action="test.rewritten")

    def test_the_time_cannot_be_backdated(self, tenant_a):
        from datetime import UTC, datetime

        old = datetime(2020, 1, 1, tzinfo=UTC)
        with tenant_context(tenant_a):
            entry = AuditLog(tenant_id=tenant_a.id, action="test.x", created_at=old)
            entry.save()
        assert entry.created_at.year > 2020


class TestIsolation:
    def test_an_isp_sees_only_its_own_entries(self, tenant_a, tenant_b):
        record("test.a", tenant_id=tenant_a.id)
        record("test.b", tenant_id=tenant_b.id)
        record("test.platform")

        with tenant_context(tenant_a):
            assert list(AuditLog.objects.values_list("action", flat=True)) == ["test.a"]
            with connection.cursor() as cursor:  # row-level security, not just the manager
                cursor.execute("SELECT action FROM audit_auditlog")
                assert cursor.fetchall() == [("test.a",)]

    def test_platform_entries_are_visible_only_unscoped(self, tenant_a):
        record("test.platform")
        with unscoped():
            assert AuditLog.objects.filter(tenant=None).count() == 1

    def test_reading_without_a_tenant_fails_loudly(self):
        with pytest.raises(NoTenantSelected):
            list(AuditLog.objects.all())

    def test_an_isp_cannot_write_into_another_isps_log(self, tenant_a, tenant_b):
        with tenant_context(tenant_a), pytest.raises(DatabaseError), transaction.atomic():
            AuditLog(tenant_id=tenant_b.id, action="test.forged").save()

    def test_an_isp_cannot_write_platform_entries(self, tenant_a):
        with tenant_context(tenant_a), pytest.raises(DatabaseError), transaction.atomic():
            AuditLog(tenant_id=None, action="test.forged").save()
