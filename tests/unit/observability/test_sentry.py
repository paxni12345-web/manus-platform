"""Unit tests for Sentry event scrubbing and safe optional initialization."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any
from unittest.mock import MagicMock

import pytest
from pydantic import SecretStr

import packages.observability.sentry as sentry_mod
from packages.observability.context import bind_context
from packages.observability.logging import REDACTED_MASK, register_secret_values
from packages.observability.sentry import (
    before_send,
    capture_exception,
    capture_message,
    init_sentry,
    is_sentry_enabled,
    scrub_sentry_event,
)


def _fake_sentry_sdk() -> Any:
    sdk = MagicMock()
    scope = MagicMock()

    @contextmanager
    def _push_scope() -> Any:
        yield scope

    sdk.push_scope = _push_scope
    sdk.capture_exception.return_value = "evt-exc-1"
    sdk.capture_message.return_value = "evt-msg-1"
    sdk._scope = scope
    return sdk


def test_init_sentry_noop_without_dsn_or_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert init_sentry(None) is False
    assert not is_sentry_enabled()

    monkeypatch.setattr(sentry_mod, "_load_sentry", lambda: None)
    assert init_sentry("https://pub@sentry.example/1") is False
    assert not is_sentry_enabled()
    assert capture_exception(RuntimeError("boom")) is None
    assert capture_message("hello") is None


def test_init_sentry_from_settings_and_capture_with_mock_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_sdk = _fake_sentry_sdk()
    monkeypatch.setattr(sentry_mod, "_load_sentry", lambda: fake_sdk)
    register_secret_values(["sentry-secret-literal-99"])

    class _Obs:
        sentry_dsn = SecretStr("https://key@sentry.example/9")

    class _Cfg:
        app_env = "staging"
        observability = _Obs()

    assert init_sentry(settings=_Cfg(), release="1.2.3", traces_sample_rate=0.25)  # type: ignore[arg-type]
    assert is_sentry_enabled()
    fake_sdk.init.assert_called_once()
    kw = fake_sdk.init.call_args.kwargs
    assert kw["dsn"] == "https://key@sentry.example/9"
    assert kw["environment"] == "staging"
    assert kw["send_default_pii"] is False
    assert kw["before_send"] is before_send

    with bind_context(request_id="req-9", task_id="tsk-9"):
        eid = capture_exception(ValueError("bad input"), step_id="stp-9")
        mid = capture_message("leak sentry-secret-literal-99", level="warning")

    assert eid == "evt-exc-1"
    assert mid == "evt-msg-1"
    fake_sdk._scope.set_tag.assert_any_call("request_id", "req-9")
    fake_sdk._scope.set_tag.assert_any_call("step_id", "stp-9")
    sent_msg = fake_sdk.capture_message.call_args.args[0]
    assert "sentry-secret-literal-99" not in sent_msg
    assert REDACTED_MASK in sent_msg
    monkeypatch.setattr(sentry_mod, "_SENTRY_ACTIVE", False)


def test_scrub_sentry_event_redacts_pii_headers_and_secrets() -> None:
    register_secret_values(["literal-db-pass-77"])
    event: dict[str, Any] = {
        "tags": {"task_id": "explicit-task"},
        "message": "auth Bearer token_abc_123456 failed literal-db-pass-77",
        "logentry": {"message": "key sk-proj-secret1234567890abcd"},
        "request": {
            "headers": {
                "Authorization": "Bearer secret",
                "X-Sandbox-Token": "tok-1",
                "X-Request-ID": "req-keep",
            },
            "data": {"password": "pw", "safe": "ok"},
            "query_string": "api_key=abc&q=1",
        },
        "user": {
            "id": "usr-1",
            "email": "a@example.com",
            "ip_address": "1.2.3.4",
            "username": "alice",
        },
        "extra": {"database_url": "postgres://u:pw@db/app", "count": 3},
        "exception": {"values": [{"value": "postgres://u:secretpass@db/app"}]},
    }

    with bind_context(request_id="req-ctx", task_id="ctx-task", user_id="usr-ctx"):
        cleaned = before_send(event)

    assert cleaned["tags"] == {
        "task_id": "explicit-task",
        "request_id": "req-ctx",
        "user_id": "usr-ctx",
    }
    assert cleaned["request"]["headers"]["Authorization"] == REDACTED_MASK
    assert cleaned["request"]["headers"]["X-Sandbox-Token"] == REDACTED_MASK
    assert cleaned["request"]["headers"]["X-Request-ID"] == "req-keep"
    assert cleaned["request"]["data"] == {"password": REDACTED_MASK, "safe": "ok"}
    assert cleaned["user"] == {
        "id": "usr-1",
        "email": REDACTED_MASK,
        "ip_address": REDACTED_MASK,
        "username": REDACTED_MASK,
    }
    assert "literal-db-pass-77" not in cleaned["message"]
    assert "sk-proj-" not in cleaned["logentry"]["message"]
    assert cleaned["extra"] == {"database_url": REDACTED_MASK, "count": 3}
    assert "secretpass" not in cleaned["exception"]["values"][0]["value"]


def test_scrub_sentry_event_attaches_user_id_when_user_missing() -> None:
    with bind_context(user_id="usr-only"):
        cleaned = scrub_sentry_event({"message": "ok"})
    assert cleaned["user"] == {"id": "usr-only"}
