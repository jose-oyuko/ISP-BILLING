"""Run code after the current transaction commits, in the same tenant context.

Use this instead of `transaction.on_commit` for anything tenant-related (decision D-013):
Django runs on_commit callbacks in whatever context is active when the transaction commits,
which may be another tenant's, or unscoped. This captures the context at registration time.

    on_commit(lambda: payment_applied.send(sender=Payment, payment_id=payment.id))
"""

import contextvars
from collections.abc import Callable

from django.db import transaction
from django.dispatch import Signal

# Sent synchronously inside the transaction, for the audit log (D-063).
# actor, before (dict), after (dict)
platform_settings_changed = Signal()


def on_commit(func: Callable[[], object], using: str | None = None) -> None:
    context = contextvars.copy_context()
    transaction.on_commit(lambda: context.run(func), using=using)
