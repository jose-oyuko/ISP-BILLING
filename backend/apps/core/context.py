"""Values that belong to the current request or Celery task.

Context variables are isolated per thread and per async task, so two requests running at the
same time can never see each other's values.
"""

from contextvars import ContextVar
from uuid import UUID

current_tenant_id: ContextVar[UUID | None] = ContextVar("current_tenant_id", default=None)
rls_bypass: ContextVar[bool] = ContextVar("rls_bypass", default=False)
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
