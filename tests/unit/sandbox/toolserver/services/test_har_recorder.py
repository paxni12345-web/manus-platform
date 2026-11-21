"""Unit tests for packages/sandbox/toolserver/services/har_recorder.py."""

from __future__ import annotations

from pathlib import Path

from packages.sandbox.toolserver.services.har_recorder import HarRecorder


def test_har_recorder_scrubs_sensitive_headers(tmp_path: Path) -> None:
    """Redacts Authorization and Cookie headers while preserving normal headers."""
    rec = HarRecorder()
    entry = rec.record_entry(
        method="GET",
        url="https://api.example/v1/me",
        status=200,
        request_headers=[
            {"name": "Authorization", "value": "Bearer super-secret"},
            {"name": "Accept", "value": "application/json"},
        ],
        response_headers=[{"name": "Set-Cookie", "value": "session=xyz"}],
    )
    req_hdrs = {h["name"]: h["value"] for h in entry["request"]["headers"]}
    resp_hdrs = {h["name"]: h["value"] for h in entry["response"]["headers"]}
    assert req_hdrs["Authorization"] == "[REDACTED]"
    assert req_hdrs["Accept"] == "application/json"
    assert resp_hdrs["Set-Cookie"] == "[REDACTED]"

    out = rec.save(tmp_path / "trace.har")
    assert "super-secret" not in out.read_text(encoding="utf-8")
