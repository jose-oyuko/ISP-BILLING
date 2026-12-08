import pytest
from django.db import transaction

from apps.core.events import on_commit
from apps.core.tenancy import get_current_tenant_id, is_unscoped, tenant_context, unscoped


@pytest.mark.django_db(transaction=True)
def test_on_commit_callback_runs_in_the_context_it_was_registered_in(tenant_a, tenant_b):
    seen = []
    with transaction.atomic():
        with tenant_context(tenant_a):
            on_commit(lambda: seen.append((get_current_tenant_id(), is_unscoped())))
        with tenant_context(tenant_b):
            pass  # the transaction commits later, outside tenant A's context
    assert seen == [(tenant_a.pk, False)]


@pytest.mark.django_db(transaction=True)
def test_on_commit_keeps_unscoped_context():
    seen = []
    with transaction.atomic(), unscoped():
        on_commit(lambda: seen.append(is_unscoped()))
    assert seen == [True]


@pytest.mark.django_db(transaction=True)
def test_on_commit_callback_is_dropped_on_rollback(tenant_a):
    seen = []
    with pytest.raises(RuntimeError), transaction.atomic(), tenant_context(tenant_a):
        on_commit(lambda: seen.append(1))
        raise RuntimeError
    assert seen == []
