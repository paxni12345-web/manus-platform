"""Deterministic offline mock server and replay handler for SDK conformance cases."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class ConformanceCase:
    """Parsed conformance test case from YAML."""

    id: str
    name: str
    description: str
    request: dict[str, Any]
    mock: dict[str, Any]
    expect: dict[str, Any]


@dataclass(frozen=True)
class MockResponse:
    """Deterministic HTTP/SSE response returned by the mock handler."""

    status: int
    headers: dict[str, str] = field(default_factory=dict)
    body: Any = None
    events: tuple[dict[str, Any], ...] = ()


def load_case(path: Path) -> ConformanceCase:
    """Load a single YAML conformance case file."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, Mapping):
        raise TypeError(f"Expected mapping in {path}")
    return ConformanceCase(
        id=str(data["id"]),
        name=str(data["name"]),
        description=str(data.get("description", "")),
        request=dict(data.get("request", {})),
        mock=dict(data.get("mock", {})),
        expect=dict(data.get("expect", {})),
    )


def load_cases(cases_dir: Path) -> dict[str, ConformanceCase]:
    """Load all *.yaml conformance cases keyed by case id."""
    cases: dict[str, ConformanceCase] = {}
    for p in sorted(cases_dir.glob("*.yaml")):
        case = load_case(p)
        cases[case.id] = case
    return cases


def redact_secret(text: str, secret: str) -> str:
    """Replace any occurrence of secret in text with a redacted placeholder."""
    if not secret:
        return text
    return text.replace(secret, "***REDACTED***")


def assert_no_key_leaked(logs: Sequence[str], api_key: str) -> bool:
    """Return True if api_key does not appear in any log or error string."""
    if not api_key:
        return True
    return all(api_key not in line for line in logs)


class ConformanceMockHandler:
    """Deterministic in-memory replay handler for all SDK conformance scenarios."""

    def __init__(self, cases: Mapping[str, ConformanceCase]) -> None:
        self._cases = dict(cases)
        self._attempts: dict[str, int] = {}
        self._idempotency_store: dict[str, MockResponse] = {}

    def reset(self) -> None:
        """Reset attempt counters and idempotency cache for deterministic replay."""
        self._attempts.clear()
        self._idempotency_store.clear()

    def handle_request(
        self,
        case_id: str,
        method: str,
        path: str,
        *,
        headers: Mapping[str, str] | None = None,
        query: Mapping[str, str] | None = None,
        body: Any = None,
    ) -> MockResponse:
        """Return deterministic MockResponse for a case invocation."""
        case = self._cases[case_id]
        req_headers = {k.lower(): v for k, v in (headers or {}).items()}
        req_query = dict(query or {})

        idem_key = req_headers.get("idempotency-key")
        if idem_key:
            cache_key = f"{case_id}:{method.upper()}:{path}:{idem_key}"
            if cache_key in self._idempotency_store:
                return self._idempotency_store[cache_key]

        attempt_key = f"{case_id}:{method.upper()}:{path}"
        attempt = self._attempts.get(attempt_key, 0) + 1
        self._attempts[attempt_key] = attempt

        mock_status = int(case.mock.get("status", 200))
        mock_retries = int(case.mock.get("retries", 0))
        expect_status = int(case.expect.get("status", mock_status))

        if mock_retries > 0 and attempt <= mock_retries:
            resp_headers = {"Retry-After": "0"} if mock_status == 429 else {}
            return MockResponse(
                status=mock_status,
                headers=resp_headers,
                body={"error": {"code": f"http_{mock_status}", "attempt": attempt}},
            )

        final_status = expect_status if mock_retries > 0 else mock_status
        if final_status >= 400:
            return MockResponse(
                status=final_status,
                headers={"X-Case-Id": case.id},
                body={"error": {"code": f"http_{final_status}", "message": case.name}},
            )

        if "events" in path:
            resp = self._build_stream_response(case, req_headers)
        elif "paginated" in case.name and method.upper() == "GET":
            resp = self._build_paginated_response(req_query.get("cursor"))
        else:
            resp = MockResponse(
                status=final_status,
                headers={
                    "X-Case-Id": case.id,
                    "X-Request-Id": f"req-{case.id}-{attempt}",
                },
                body={"id": f"res-{case.id}", "ok": True, "echo": body},
            )

        if idem_key:
            self._idempotency_store[f"{case_id}:{method.upper()}:{path}:{idem_key}"] = (
                resp
            )
        return resp

    def _build_paginated_response(self, cursor: str | None) -> MockResponse:
        pages: dict[str | None, tuple[list[dict[str, str]], str | None]] = {
            None: ([{"id": "t1"}, {"id": "t2"}], "c2"),
            "c2": ([{"id": "t3"}, {"id": "t4"}], "c3"),
            "c3": ([{"id": "t5"}], None),
        }
        items, next_cursor = pages.get(cursor, ([], None))
        return MockResponse(
            status=200,
            body={
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            },
        )

    def _build_stream_response(
        self,
        case: ConformanceCase,
        req_headers: Mapping[str, str],
    ) -> MockResponse:
        all_events = (
            {"id": "1", "type": "task.created", "data": {"task_id": "t1"}},
            {"id": "2", "type": "future.unknown_event", "data": {"raw": True}},
            {"id": "3", "type": "task.completed", "data": {"task_id": "t1"}},
        )
        last_id = req_headers.get("last-event-id")
        if last_id is not None:
            filtered = tuple(e for e in all_events if int(str(e["id"])) > int(last_id))
            return MockResponse(
                status=200,
                headers={"Content-Type": "text/event-stream"},
                events=filtered,
            )
        if "reconnect" in case.name:
            return MockResponse(
                status=200,
                headers={"Content-Type": "text/event-stream"},
                events=all_events[:1],
            )
        return MockResponse(
            status=200, headers={"Content-Type": "text/event-stream"}, events=all_events
        )
