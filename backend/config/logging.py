"""One-line JSON logs, easy to search and ship to a log service (standards section 2)."""

import json
import logging
from datetime import UTC, datetime

from apps.core.context import current_tenant_id, request_id

# Attributes every LogRecord has; anything else was passed with `extra=` and is kept.
_STANDARD_ATTRS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Added automatically so every line can be traced to a request and a tenant.
        if (rid := request_id.get()) is not None:
            entry["request_id"] = rid
        if (tid := current_tenant_id.get()) is not None:
            entry["tenant_id"] = str(tid)
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS:
                entry[key] = value
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)
