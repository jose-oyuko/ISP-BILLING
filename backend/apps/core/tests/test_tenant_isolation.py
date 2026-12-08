"""Tenant isolation: one ISP must never see or change another ISP's data.

Every test uses two tenants (A and B) and the test-only `Widget` model, which is set up exactly
like a real tenant-owned table (TenantModel + RLS policy).
"""

import pytest
from django.db import DatabaseError, connection, connections, transaction
from django.db.backends.postgresql import base as django_postgres

from apps.core.exceptions import CrossTenantWrite, NoTenantSelected
from apps.core.tenancy import get_current_tenant_id, is_unscoped, tenant_context, unscoped
from tests.testapp.models import Widget


@pytest.fixture
def widgets(tenant_a, tenant_b):
    with tenant_context(tenant_a):
        Widget.objects.create(name="a-1")
        Widget.objects.create(name="a-2")
    with tenant_context(tenant_b):
        Widget.objects.create(name="b-1")


def raw_names() -> list[str]:
    """Raw SQL with NO tenant filter: the "developer forgot" case. Only RLS protects it."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT name FROM testapp_widget ORDER BY name")
        return [row[0] for row in cursor.fetchall()]


def ids_of(names: list[str]) -> list:
    with unscoped():
        return list(Widget.objects.filter(name__in=names).values_list("id", flat=True))


# --- Reading ------------------------------------------------------------------------------


@pytest.mark.django_db
class TestReading:
    def test_orm_returns_only_current_tenant_rows(self, widgets, tenant_a):
        with tenant_context(tenant_a):
            assert sorted(Widget.objects.values_list("name", flat=True)) == ["a-1", "a-2"]

    def test_raw_sql_without_filter_returns_only_current_tenant_rows(self, widgets, tenant_b):
        with tenant_context(tenant_b):
            assert raw_names() == ["b-1"]

    def test_raw_sql_with_no_tenant_selected_returns_nothing(self, widgets):
        assert raw_names() == []

    def test_orm_with_no_tenant_selected_fails_loudly(self, widgets):
        with pytest.raises(NoTenantSelected):
            list(Widget.objects.all())

    def test_fetching_another_tenants_row_by_id_finds_nothing(self, widgets, tenant_a):
        (b_id,) = ids_of(["b-1"])
        with tenant_context(tenant_a), pytest.raises(Widget.DoesNotExist):
            Widget.objects.get(pk=b_id)

    def test_raw_sql_by_id_of_another_tenants_row_finds_nothing(self, widgets, tenant_a):
        (b_id,) = ids_of(["b-1"])
        with tenant_context(tenant_a), connection.cursor() as cursor:
            cursor.execute("SELECT name FROM testapp_widget WHERE id = %s", [b_id])
            assert cursor.fetchall() == []

    def test_unscoped_sees_every_tenant(self, widgets):
        with unscoped():
            assert raw_names() == ["a-1", "a-2", "b-1"]
            assert Widget.objects.count() == 3

    def test_tenant_context_inside_unscoped_is_scoped_again(self, widgets, tenant_a):
        with unscoped(), tenant_context(tenant_a):
            assert raw_names() == ["a-1", "a-2"]

    def test_leaving_a_tenant_context_hides_its_rows_again(self, widgets, tenant_a):
        with tenant_context(tenant_a):
            assert raw_names() == ["a-1", "a-2"]
        assert raw_names() == []


# --- Writing ------------------------------------------------------------------------------


@pytest.mark.django_db
class TestWriting:
    def test_raw_update_cannot_touch_another_tenants_rows(self, widgets, tenant_a):
        with tenant_context(tenant_a), connection.cursor() as cursor:
            cursor.execute("UPDATE testapp_widget SET name = 'hacked'")
            assert cursor.rowcount == 2  # only A's own two rows
        with unscoped():
            assert Widget.objects.filter(name="b-1").exists()

    def test_raw_delete_cannot_touch_another_tenants_rows(self, widgets, tenant_a):
        with tenant_context(tenant_a), connection.cursor() as cursor:
            cursor.execute("DELETE FROM testapp_widget")
            assert cursor.rowcount == 2
        with unscoped():
            assert list(Widget.objects.values_list("name", flat=True)) == ["b-1"]

    def test_raw_insert_into_another_tenant_is_rejected_by_database(self, tenant_a, tenant_b):
        with (
            tenant_context(tenant_a),
            pytest.raises(DatabaseError),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute(
                "INSERT INTO testapp_widget (id, created_at, updated_at, name, tenant_id) "
                "VALUES (gen_random_uuid(), now(), now(), 'sneaky', %s)",
                [tenant_b.pk],
            )

    def test_raw_update_moving_a_row_to_another_tenant_is_rejected(
        self, widgets, tenant_a, tenant_b
    ):
        with (
            tenant_context(tenant_a),
            pytest.raises(DatabaseError),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute("UPDATE testapp_widget SET tenant_id = %s", [tenant_b.pk])

    def test_bulk_create_into_another_tenant_is_rejected_by_database(self, tenant_a, tenant_b):
        # bulk_create skips save(), so only the database policy stands in the way.
        with tenant_context(tenant_a), pytest.raises(DatabaseError), transaction.atomic():
            Widget.objects.bulk_create([Widget(name="sneaky", tenant_id=tenant_b.pk)])

    def test_new_rows_get_the_current_tenant_automatically(self, tenant_a):
        with tenant_context(tenant_a):
            widget = Widget.objects.create(name="x")
        assert widget.tenant_id == tenant_a.pk

    def test_saving_without_a_tenant_fails(self, db):
        with pytest.raises(NoTenantSelected):
            Widget(name="orphan").save()

    def test_saving_another_tenants_object_fails(self, widgets, tenant_a, tenant_b):
        with tenant_context(tenant_b):
            b_widget = Widget.objects.get(name="b-1")
        b_widget.name = "changed"
        with tenant_context(tenant_a), pytest.raises(CrossTenantWrite):
            b_widget.save()


# --- Context handling ---------------------------------------------------------------------


@pytest.mark.django_db
class TestContext:
    def test_context_is_restored_after_exit(self, tenant_a, tenant_b):
        with tenant_context(tenant_a):
            with tenant_context(tenant_b):
                assert get_current_tenant_id() == tenant_b.pk
            assert get_current_tenant_id() == tenant_a.pk
        assert get_current_tenant_id() is None
        assert is_unscoped() is False

    def test_context_is_restored_after_an_exception(self, tenant_a):
        with pytest.raises(ValueError), tenant_context(tenant_a):
            raise ValueError
        assert get_current_tenant_id() is None

    def test_accepts_tenant_uuid_and_string(self, tenant_a):
        with tenant_context(tenant_a.pk) as tid:
            assert tid == tenant_a.pk
        with tenant_context(str(tenant_a.pk)) as tid:
            assert tid == tenant_a.pk

    def test_rejects_other_types(self):
        with pytest.raises(TypeError), tenant_context(123):
            pass


# --- Rollbacks must never leave the connection on the wrong tenant -------------------------
#
# PostgreSQL undoes settings changed inside a transaction that is rolled back. Our backend
# remembers the last tenant it sent; if it didn't forget that memory on rollback, it would skip
# re-sending, and the connection would silently stay on the previous tenant.


def _switch_tenant_at_start_of_rolled_back_transaction(tenant_a, tenant_b) -> list[str]:
    with tenant_context(tenant_a):
        raw_names()  # connection is now on A
    with tenant_context(tenant_b):
        with pytest.raises(RuntimeError), transaction.atomic():
            raw_names()  # first statement of the transaction switches the connection to B...
            raise RuntimeError  # ...and the rollback silently puts it back on A
        return raw_names()  # must be B's rows, not A's


@pytest.mark.django_db(transaction=True)
def test_transaction_rollback_does_not_leave_wrong_tenant(widgets, tenant_a, tenant_b):
    assert _switch_tenant_at_start_of_rolled_back_transaction(tenant_a, tenant_b) == ["b-1"]


@pytest.mark.django_db(transaction=True)
def test_rollback_protection_is_what_makes_the_previous_test_pass(
    widgets, tenant_a, tenant_b, monkeypatch
):
    """Proves the danger is real: without our rollback handling, tenant A's rows leak to B."""
    monkeypatch.setattr(
        type(connections["default"]), "_rollback", django_postgres.DatabaseWrapper._rollback
    )
    leaked = _switch_tenant_at_start_of_rolled_back_transaction(tenant_a, tenant_b)
    assert leaked == ["a-1", "a-2"]


@pytest.mark.django_db
def test_savepoint_rolled_back_under_another_tenant_does_not_leave_wrong_tenant(
    widgets, tenant_a, tenant_b
):
    with tenant_context(tenant_a):
        raw_names()
        savepoint = transaction.savepoint()  # taken while the connection is on A
    with tenant_context(tenant_b):
        raw_names()  # switches to B after the savepoint
        transaction.savepoint_rollback(savepoint)  # PostgreSQL puts the connection back on A
        assert raw_names() == ["b-1"]


@pytest.mark.django_db
def test_nested_atomic_blocks_keep_the_right_tenant(widgets, tenant_a, tenant_b):
    with tenant_context(tenant_a):
        raw_names()
    with tenant_context(tenant_b):
        with pytest.raises(RuntimeError), transaction.atomic():
            raw_names()
            raise RuntimeError
        assert raw_names() == ["b-1"]


@pytest.mark.django_db(transaction=True)
def test_failed_inner_savepoint_under_another_tenant_keeps_outer_work(tenant_a, tenant_b):
    """Per-tenant savepoints inside one transaction: a failure in one must not doom the rest.

    The inner tenant context ends before the savepoint is rolled back, inside an aborted
    transaction. Re-sending tenant settings at that moment would fail and lose all outer work.
    """
    with transaction.atomic(), tenant_context(tenant_a):
        Widget.objects.create(name="kept")
        try:
            with transaction.atomic(), tenant_context(tenant_b), connection.cursor() as cursor:
                cursor.execute("SELECT 1 / 0")  # aborts the transaction
        except DatabaseError:
            pass
        Widget.objects.create(name="also-kept")

    with tenant_context(tenant_a):
        assert sorted(Widget.objects.values_list("name", flat=True)) == ["also-kept", "kept"]


def test_server_side_cursors_are_disabled():
    """Named cursors re-read the tenant setting on every fetch, so switching tenant while
    iterating would change what the loop sees. Client-side cursors don't have that problem."""
    assert connection.settings_dict["DISABLE_SERVER_SIDE_CURSORS"] is True


@pytest.mark.django_db
def test_iterator_unaffected_by_tenant_switch_inside_loop(widgets, tenant_a, tenant_b):
    seen = []
    with unscoped(), transaction.atomic():
        for widget in Widget.objects.order_by("name").iterator(chunk_size=1):
            seen.append(widget.name)
            with tenant_context(tenant_a):
                raw_names()  # changes the connection's tenant mid-loop
    assert seen == ["a-1", "a-2", "b-1"]
