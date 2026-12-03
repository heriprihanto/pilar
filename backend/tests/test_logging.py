import json
import logging

from app.core.logging import JsonFormatter


def test_json_log_whitelists_fields():
    record = logging.LogRecord("pilar", logging.INFO, "", 0, "http_request", (), None)
    record.request_id = "request-id"
    record.token = "private-token"
    record.status_code = 200
    payload = json.loads(JsonFormatter().format(record))
    assert payload["request_id"] == "request-id"
    assert payload["status_code"] == 200
    assert payload["timestamp"].endswith("+00:00")
    assert "private-token" not in json.dumps(payload)
