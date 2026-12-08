"""Values that belong to the current request or Celery task.

Context variables are isolated per thread and per async task, so two requests running at the
same time can never see each other's values.
"""

from contextvars import ContextVar
from uuid import UUID

current_tenant_id: ContextVar[UUID | None] = ContextVar("current_tenant_id", default=None)
rls_bypass: ContextVar[bool] = ContextVar("rls_bypass", default=False)
request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
# Who is calling, for the audit log. Empty outside a request (e.g. Celery tasks, commands).
client_ip: ContextVar[str | None] = ContextVar("client_ip", default=None)
user_agent: ContextVar[str] = ContextVar("user_agent", default="")
