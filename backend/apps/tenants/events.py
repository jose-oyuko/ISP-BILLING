"""News from the tenants app (mainly for audit).

Sent synchronously inside the transaction that makes the change (decision D-063).
"""

from django.dispatch import Signal

# tenant, actor (User or None for system), after (dict)
tenant_created = Signal()
# tenant, actor, before (dict), after (dict): only the fields that changed
tenant_updated = Signal()
