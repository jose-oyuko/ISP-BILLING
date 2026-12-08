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


def test_request_and_tenant_ids_are_added_from_context():
    import uuid

    from apps.core.context import request_id
    from apps.core.tenancy import tenant_context

    tenant_id = uuid.uuid4()
    token = request_id.set("req-123")
    try:
        with tenant_context(tenant_id):
            entry = _format(logging.makeLogRecord({"msg": "hello"}))
    finally:
        request_id.reset(token)

    assert entry["request_id"] == "req-123"
    assert entry["tenant_id"] == str(tenant_id)


def test_no_context_fields_outside_a_request():
    entry = _format(logging.makeLogRecord({"msg": "hello"}))

    assert "request_id" not in entry
    assert "tenant_id" not in entry
