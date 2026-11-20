"""Unit tests for packages/observability/logging.py structured JSON and redaction.

Verifies ContextVar injection, secret masking, safe token counters, and formatters.
"""

from __future__ import annotations

import io
import json
import logging as stdlib_logging
from typing import Any

from packages.observability.context import bind, clear_context
from packages.observability.logging import (
    REDACTED_MASK,
    ConsoleLogFormatter,
    JsonLogFormatter,
    configure_logging,
    get_logger,
    redact_sensitive_data,
    redact_text_secrets,
    register_secret_values,
)


def test_logger_injects_context_and_masks_secrets() -> None:
    clear_context()
    buf = io.StringIO()
    configure_logging(
        level="INFO",
        log_format="json",
        stream=buf,
        extra_secrets=["my-ultra-secret-value-42"],
    )
    log = get_logger("test.obs").bind(provider="anthropic")
    with bind(request_id="req_1", task_id="tsk_123", step_id="stp_456"):
        log.info(
            "calling llm with key sk-ant-abcdef123456 and my-ultra-secret-value-42",
            api_key="raw-key-value",
            tokens_in=150,
            tokens_out=60,
        )

    lines = [line for line in buf.getvalue().splitlines() if line.strip()]
    assert len(lines) == 1
    payload: dict[str, Any] = json.loads(lines[0])
    assert payload["task_id"] == "tsk_123"
    assert payload["step_id"] == "stp_456"
    assert payload["request_id"] == "req_1"
    assert payload["api_key"] == REDACTED_MASK
    assert payload["tokens_in"] == 150
    assert payload["tokens_out"] == 60
    assert "sk-ant-" not in lines[0]
    assert "my-ultra-secret-value-42" not in lines[0]


def test_redact_text_and_nested_mapping() -> None:
    register_secret_values(["custom-db-token-999"])
    raw_url = "redis://:supersecretpass@localhost:6379/0"
    scrubbed = redact_text_secrets(f"connecting to {raw_url} with Bearer tok_12345678")
    assert "supersecretpass" not in scrubbed
    assert "tok_12345678" not in scrubbed

    nested = redact_sensitive_data(
        {"authorization": "Bearer abc", "nested": {"password": "pw", "tokens_out": 8}}
    )
    assert nested["authorization"] == REDACTED_MASK
    assert nested["nested"]["password"] == REDACTED_MASK
    assert nested["nested"]["tokens_out"] == 8


def test_stdlib_json_and_console_formatters() -> None:
    clear_context()
    record = stdlib_logging.LogRecord(
        "app", stdlib_logging.WARNING, __file__, 10, "msg sk-1234567890abcdef", (), None
    )
    record.structured_fields = {"dsn": "postgres://u:pw@db/app", "ok": True}
    with bind(task_id="tsk_fmt"):
        rendered_json = json.loads(JsonLogFormatter().format(record))
        rendered_console = ConsoleLogFormatter().format(record)
    assert rendered_json["task_id"] == "tsk_fmt"
    assert rendered_json["dsn"] == REDACTED_MASK
    assert "sk-1234567890abcdef" not in rendered_json["event"]
    assert "tsk_fmt" in rendered_console
    assert "ok=True" in rendered_console
