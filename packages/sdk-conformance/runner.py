"""Subprocess and adapter conformance runner for multi-language SDKs."""

from __future__ import annotations

import json
import subprocess  # noqa: S404
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class CaseResult:
    """Result of executing a single conformance case against one SDK."""

    case_id: str
    language: str
    sdk_version: str
    passed: bool
    duration_ms: float
    status_code: int | None = None
    error: str | None = None


@dataclass(frozen=True)
class LanguageRunSummary:
    """Aggregated conformance results for one SDK language and version."""

    language: str
    sdk_version: str
    results: tuple[CaseResult, ...] = field(default_factory=tuple)

    @property
    def passed_count(self) -> int:
        """Number of passing cases."""
        return sum(1 for r in self.results if r.passed)

    @property
    def failed_count(self) -> int:
        """Number of failing cases."""
        return sum(1 for r in self.results if not r.passed)


CaseExecutor = Callable[[dict[str, Any]], dict[str, Any]]


def load_case_dicts(cases_dir: Path) -> list[dict[str, Any]]:
    """Load all conformance case YAML files sorted by filename."""
    cases: list[dict[str, Any]] = []
    for path in sorted(cases_dir.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cases.append(raw)
    return cases


def make_subprocess_executor(
    command: Sequence[str], *, timeout_s: float = 15.0
) -> CaseExecutor:
    """Create a CaseExecutor invoking an SDK harness via JSON stdin/stdout."""

    def _run(case: dict[str, Any]) -> dict[str, Any]:
        proc = subprocess.run(  # noqa: S603
            list(command),
            input=json.dumps(case),
            text=True,
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            return {
                "status": 0,
                "error": proc.stderr.strip() or f"exit {proc.returncode}",
                "logs": [],
            }
        parsed = json.loads(proc.stdout)
        return (
            dict(parsed)
            if isinstance(parsed, dict)
            else {"status": 0, "error": "invalid json"}
        )

    return _run


class ConformanceRunner:
    """Execute conformance cases against SDK language harnesses."""

    def __init__(
        self, cases_dir: Path, *, api_key: str = "sk-test-secret-12345"
    ) -> None:
        self._cases = load_case_dicts(cases_dir)
        self._api_key = api_key

    @property
    def cases(self) -> list[dict[str, Any]]:
        """Return loaded conformance cases."""
        return list(self._cases)

    def run_language(
        self,
        language: str,
        sdk_version: str,
        executor: CaseExecutor,
        *,
        case_ids: Sequence[str] | None = None,
    ) -> LanguageRunSummary:
        """Run all (or selected) conformance cases for one SDK language."""
        selected = set(case_ids) if case_ids is not None else None
        results: list[CaseResult] = []

        for case in self._cases:
            cid = str(case["id"])
            if selected is not None and cid not in selected:
                continue
            t0 = time.perf_counter()
            try:
                out = executor(case)
            except Exception as exc:
                results.append(
                    CaseResult(
                        case_id=cid,
                        language=language,
                        sdk_version=sdk_version,
                        passed=False,
                        duration_ms=(time.perf_counter() - t0) * 1000.0,
                        error=str(exc),
                    )
                )
                continue

            dur_ms = (time.perf_counter() - t0) * 1000.0
            expect = case.get("expect", {})
            actual_status = out.get("status")
            logs = [str(x) for x in out.get("logs", [])]
            key_leaked = bool(expect.get("never_log_key", True)) and any(
                self._api_key in line for line in logs
            )
            status_ok = actual_status == expect.get("status")
            passed = status_ok and not key_leaked and not out.get("error")
            error_msg = out.get("error")
            if key_leaked:
                error_msg = "API key leaked in logs"
            elif not status_ok and not error_msg:
                error_msg = (
                    f"Expected status {expect.get('status')}, got {actual_status}"
                )

            results.append(
                CaseResult(
                    case_id=cid,
                    language=language,
                    sdk_version=sdk_version,
                    passed=passed,
                    duration_ms=dur_ms,
                    status_code=int(actual_status)
                    if isinstance(actual_status, int)
                    else None,
                    error=str(error_msg) if error_msg else None,
                )
            )

        return LanguageRunSummary(
            language=language, sdk_version=sdk_version, results=tuple(results)
        )
