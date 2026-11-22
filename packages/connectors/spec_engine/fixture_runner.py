"""Standardized respx-backed fixture runner for spec-driven connectors.

Callers: scripts/check_connectors.py, CI test suites.
Constraints: Plays recorded.json fixtures through respx without real network calls.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import respx

from packages.connectors.http import ConnectorHttpClient
from packages.connectors.spec_engine.auth_strategies import VaultAuthStore
from packages.connectors.spec_engine.connector import SpecConnector
from packages.connectors.spec_engine.schema import ConnectorSpecFile
from packages.connectors.vault import EnvelopeVault
from packages.contracts.connector import ConnectorAccount

_DEFAULT_ACCOUNT_ID = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
_DEFAULT_OWNER_ID = "01ARZ3NDEKTSV4RRFFQ69G5FAW"


@dataclass(frozen=True, slots=True)
class FixtureCaseResult:
    """Result of executing a single recorded fixture case."""

    name: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True, slots=True)
class FixtureSuiteResult:
    """Aggregated outcome of running all fixture cases for a connector."""

    connector_id: str
    total: int
    passed: int
    cases: list[FixtureCaseResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True if all fixture cases passed."""
        return self.total > 0 and self.passed == self.total


def _default_account(spec: ConnectorSpecFile) -> ConnectorAccount:
    return ConnectorAccount(
        id=_DEFAULT_ACCOUNT_ID,
        owner_type="user",
        owner_id=_DEFAULT_OWNER_ID,
        connector_id=spec.id,
        scopes_granted=frozenset(spec.auth.scopes),
    )


def _default_auth_store(
    spec: ConnectorSpecFile, account_id: str
) -> VaultAuthStore | None:
    if spec.auth.type == "none":
        return None
    vault = EnvelopeVault(
        master_keys={"k1": b"fixture-runner-master-key-32bytes"},
        active_key_id="k1",
    )
    store = VaultAuthStore(vault)
    store.store_secret(
        account_id,
        {"access_token": "fixture-token", "api_key": "fixture-key"},
    )
    return store


async def run_recorded_fixtures(
    spec: ConnectorSpecFile,
    recorded_path: Path,
) -> FixtureSuiteResult:
    """Execute all fixture cases in recorded.json against SpecConnector via respx."""
    raw_text = await asyncio.to_thread(recorded_path.read_text, encoding="utf-8")
    raw = json.loads(raw_text)
    cases_data: list[dict[str, Any]] = (
        raw if isinstance(raw, list) else raw.get("cases", [])
    )
    if not cases_data:
        return FixtureSuiteResult(
            connector_id=spec.id,
            total=0,
            passed=0,
            cases=[FixtureCaseResult("empty", False, "No fixture cases found")],
        )

    account = _default_account(spec)
    results: list[FixtureCaseResult] = []

    for idx, case in enumerate(cases_data):
        case_name = str(case.get("name") or f"case_{idx}")
        tool_name = str(case["tool"])
        args = dict(case.get("args") or {})
        mocks: list[dict[str, Any]] = list(case.get("http_mocks") or [])
        expect = dict(case.get("expect") or {})

        with respx.mock(assert_all_mocked=False) as router:
            for mock in mocks:
                method = str(mock.get("method", "GET")).upper()
                url = str(mock["url"])
                status_code = int(mock.get("status_code", 200))
                headers = dict(mock.get("headers") or {})
                if "json" in mock:
                    router.request(method, url).mock(
                        return_value=httpx.Response(
                            status_code, json=mock["json"], headers=headers
                        )
                    )
                else:
                    router.request(method, url).mock(
                        return_value=httpx.Response(
                            status_code,
                            text=str(mock.get("body", "")),
                            headers=headers,
                        )
                    )

            async with httpx.AsyncClient() as raw_client:
                http_client = ConnectorHttpClient(
                    connector_id=spec.id, client=raw_client
                )
                auth_store = _default_auth_store(spec, account.id)
                connector = SpecConnector(
                    spec, auth_store=auth_store, http_client=http_client
                )
                tool_map = {t.name: t for t in connector.tools(account)}
                tool_def = tool_map.get(tool_name)
                if tool_def is None or tool_def.handler is None:
                    results.append(
                        FixtureCaseResult(
                            case_name, False, f"Unknown tool: {tool_name!r}"
                        )
                    )
                    continue

                try:
                    output = await tool_def.handler(args)
                    if expect.get("error"):
                        results.append(
                            FixtureCaseResult(
                                case_name,
                                False,
                                f"Expected error {expect['error']!r}, got success",
                            )
                        )
                        continue
                    needle = expect.get("contains")
                    if needle is not None and str(needle) not in output:
                        results.append(
                            FixtureCaseResult(
                                case_name,
                                False,
                                f"Expected {needle!r} in output",
                            )
                        )
                        continue
                    results.append(FixtureCaseResult(case_name, True, "ok"))
                except Exception as exc:
                    expected_err = expect.get("error")
                    if expected_err and expected_err in type(exc).__name__:
                        results.append(FixtureCaseResult(case_name, True, "ok"))
                    else:
                        results.append(
                            FixtureCaseResult(
                                case_name,
                                False,
                                f"Unexpected error {type(exc).__name__}: {exc}",
                            )
                        )

    passed_count = sum(1 for r in results if r.passed)
    return FixtureSuiteResult(
        connector_id=spec.id,
        total=len(results),
        passed=passed_count,
        cases=results,
    )


__all__ = ["FixtureCaseResult", "FixtureSuiteResult", "run_recorded_fixtures"]
