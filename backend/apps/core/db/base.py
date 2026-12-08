"""PostgreSQL backend that keeps the connection's tenant settings in step with the context.

Before any query runs, the connection must hold the current tenant in `app.tenant_id` (and the
`app.bypass_rls` flag), because the row-level security policies read them. Doing that here,
for every cursor, means no view, task or raw SQL can forget to do it.

To avoid an extra round trip per query, the last values sent are remembered per connection
and only re-sent when the context changes. That memory is cleared whenever PostgreSQL could
have undone the settings: a new connection, a rollback, or a rollback to a savepoint
(PostgreSQL reverts SET inside a transaction that is rolled back).
"""

from django.db.backends.postgresql import base

from apps.core.tenancy import db_settings

_SET_TENANT_SQL = (
    "SELECT set_config('app.tenant_id', %s, false), set_config('app.bypass_rls', %s, false)"
)


class DatabaseWrapper(base.DatabaseWrapper):
    _rls_state: tuple[str, str] | None = None

    def init_connection_state(self) -> None:
        super().init_connection_state()
        self._rls_state = None

    def create_cursor(self, name=None):
        self._sync_tenant_settings()
        return super().create_cursor(name)

    def _sync_tenant_settings(self) -> None:
        wanted = db_settings()
        if wanted == self._rls_state:
            return
        with self.connection.cursor() as cursor:
            cursor.execute(_SET_TENANT_SQL, wanted)
        self._rls_state = wanted

    def _rollback(self):
        try:
            return super()._rollback()
        finally:
            self._rls_state = None

    # Savepoint statements run on a plain cursor, without syncing tenant settings first: they
    # don't read tenant data, and the context may already have changed while the transaction
    # is aborted, when any extra statement (like set_config) would fail and doom the
    # whole outer transaction.

    def _savepoint_sql(self, sql: str) -> None:
        with self.wrap_database_errors, self.connection.cursor() as cursor:
            cursor.execute(sql)

    def _savepoint(self, sid):
        self._savepoint_sql(self.ops.savepoint_create_sql(sid))

    def _savepoint_commit(self, sid):
        self._savepoint_sql(self.ops.savepoint_commit_sql(sid))

    def _savepoint_rollback(self, sid):
        try:
            self._savepoint_sql(self.ops.savepoint_rollback_sql(sid))
        finally:
            self._rls_state = None
