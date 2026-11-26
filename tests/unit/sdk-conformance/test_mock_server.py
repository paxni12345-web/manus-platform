"""Unit tests for packages/sdk-conformance/mock_server.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def _load_mod(name: str, rel_path: str) -> ModuleType:
    root = Path(__file__).resolve().parents[3]
    path = root / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_mock_mod = _load_mod(
    "sdk_conformance_mock_server", "packages/sdk-conformance/mock_server.py"
)


def test_deterministic_replay_across_all_cases() -> None:
    cases_dir = Path(__file__).resolve().parents[3] / "packages/sdk-conformance/cases"
    cases = _mock_mod.load_cases(cases_dir)
    assert len(cases) == 40

    handler = _mock_mod.ConformanceMockHandler(cases)
    r1 = handler.handle_request("C001", "POST", "/v1/tasks", body={"prompt": "hi"})
    handler.reset()
    r2 = handler.handle_request("C001", "POST", "/v1/tasks", body={"prompt": "hi"})
    assert r1 == r2
    assert r1.status == 200


def test_retry_429_pagination_stream_and_redaction() -> None:
    cases_dir = Path(__file__).resolve().parents[3] / "packages/sdk-conformance/cases"
    cases = _mock_mod.load_cases(cases_dir)
    handler = _mock_mod.ConformanceMockHandler(cases)

    # C018 has mock.status=429 and mock.retries=2 -> 429, 429, then 200
    assert handler.handle_request("C018", "GET", "/v1/events").status == 429
    assert handler.handle_request("C018", "GET", "/v1/events").status == 429
    assert handler.handle_request("C018", "GET", "/v1/events").status == 200

    # C003 pagination returns 3 deterministic pages
    p1 = handler.handle_request("C003", "GET", "/v1/tasks")
    p2 = handler.handle_request("C003", "GET", "/v1/tasks", query={"cursor": "c2"})
    p3 = handler.handle_request("C003", "GET", "/v1/tasks", query={"cursor": "c3"})
    assert p1.body["next_cursor"] == "c2"
    assert p2.body["next_cursor"] == "c3"
    assert p3.body["has_more"] is False

    # C011 stream reconnect with Last-Event-ID resumes after event 1
    s1 = handler.handle_request("C011", "GET", "/v1/events")
    s2 = handler.handle_request(
        "C011", "GET", "/v1/events", headers={"Last-Event-ID": "1"}
    )
    assert len(s1.events) == 1
    assert [e["id"] for e in s2.events] == ["2", "3"]

    assert (
        _mock_mod.redact_secret("Authorization: Bearer sk-123", "sk-123")
        == "Authorization: Bearer ***REDACTED***"
    )
    assert _mock_mod.assert_no_key_leaked(["ok"], "sk-123") is True
    assert _mock_mod.assert_no_key_leaked(["key=sk-123"], "sk-123") is False
