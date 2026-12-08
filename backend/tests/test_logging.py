import json
import logging

from config.logging import JsonFormatter


def _format(record: logging.LogRecord) -> dict:
    return json.loads(JsonFormatter().format(record))


def test_log_line_is_json_with_core_fields():
    record = logging.makeLogRecord({"name": "payments", "levelname": "INFO", "msg": "applied"})

    entry = _format(record)

    assert entry["logger"] == "payments"
    assert entry["level"] == "INFO"
    assert entry["message"] == "applied"
    assert "time" in entry


def test_extra_fields_are_included():
    record = logging.makeLogRecord({"msg": "applied", "tenant_id": "t-1", "payment_id": "p-9"})

    entry = _format(record)

    assert entry["tenant_id"] == "t-1"
    assert entry["payment_id"] == "p-9"
