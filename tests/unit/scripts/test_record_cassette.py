"""Unit tests for scripts/record_cassette.py."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest

from scripts.record_cassette import (
    REDACTED_VALUE,
    build_cassette_entry,
    compute_request_hash,
    load_cassette,
    main,
    save_cassette,
    scrub_secrets,
    scrub_text,
)


def test_scrub_text_and_secrets_redacts_tokens_and_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scrubs known API key formats, env secrets, query secrets, and URL passwords."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-env-secret-value-123456")
    raw = (
        "Bearer my-secret-token-99999 "
        "https://user:topsecretpass@example.com/path?api_key=abc123xyz "
        "sk-ant-env-secret-value-123456"
    )
    cleaned = scrub_text(raw, extra_secrets=["custom-literal-secret"])
    assert "my-secret-token-99999" not in cleaned
    assert "topsecretpass" not in cleaned
    assert "abc123xyz" not in cleaned
    assert "sk-ant-env-secret-value-123456" not in cleaned
    assert REDACTED_VALUE in cleaned

    nested = scrub_secrets(
        {"headers": {"authorization": "Bearer xyz123456"}, "api_key": "raw-key"}
    )
    assert nested["headers"]["authorization"] == REDACTED_VALUE
    assert nested["api_key"] == REDACTED_VALUE


def test_cassette_hash_build_and_roundtrip_save_load(tmp_path: Path) -> None:
    """Builds canonical entries, replaces matching hashes, and preserves YAML schema."""
    req = {"model": "claude-haiku-4-5", "messages": [{"role": "user", "content": "hi"}]}
    entry = build_cassette_entry(
        req, {"text": "ok", "token": "secret-val"}, "anthropic", latency_ms=18
    )
    assert entry["request_hash"] == compute_request_hash(req)
    assert entry["response"]["token"] == REDACTED_VALUE

    out = tmp_path / "cassettes" / "sample.yaml"
    save_cassette(out, [entry])
    entry2 = build_cassette_entry(req, {"text": "updated"}, "anthropic", latency_ms=12)
    save_cassette(out, [entry2], append=True)

    loaded = load_cassette(out)
    assert loaded["version"] == 1
    assert len(loaded["entries"]) == 1
    assert loaded["entries"][0]["response"]["text"] == "updated"


def test_record_cassette_cli_offline_with_mocked_https(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercises CLI end-to-end with mocked HTTPSConnection and secret redaction."""

    class _FakeConn:
        def __init__(
            self, _host: str, port: int | None = None, timeout: float = 0.0
        ) -> None:
            self.port = port
            self.timeout = timeout

        def request(
            self, _method: str, _target: str, _body: bytes, _hdrs: dict[str, Any]
        ) -> None:
            return None

        def getresponse(self) -> Any:
            payload = json.dumps(
                {"id": "msg_1", "api_key": "sk-ant-live-secret-9999999"}
            )
            return type(
                "_Resp",
                (),
                {"status": 200, "read": lambda _self: payload.encode("utf-8")},
            )()

        def close(self) -> None:
            return None

    monkeypatch.setattr("http.client.HTTPSConnection", _FakeConn)
    monkeypatch.setenv("TEST_RECORDER_KEY", "sk-ant-live-secret-9999999")
    out = tmp_path / "rec.yaml"
    rc = main(
        [
            "--provider",
            "anthropic",
            "--prompt",
            "Hello",
            "--out",
            str(out),
            "--api-key-env",
            "TEST_RECORDER_KEY",
        ]
    )
    assert rc == 0
    raw_yaml = out.read_text("utf-8")
    assert "sk-ant-live-secret-9999999" not in raw_yaml
    assert REDACTED_VALUE in raw_yaml

    monkeypatch.delenv("TEST_RECORDER_KEY")
    stderr = io.StringIO()
    monkeypatch.setattr("sys.stderr", stderr)
    assert (
        main(
            [
                "--prompt",
                "Hello",
                "--out",
                str(out),
                "--api-key-env",
                "TEST_RECORDER_KEY",
            ]
        )
        == 2
    )
