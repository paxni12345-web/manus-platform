"""Unit tests for spec_engine.healthcheck."""

from __future__ import annotations

import httpx
import respx

from packages.connectors.http import ConnectorHttpClient
from packages.connectors.spec_engine.healthcheck import run_healthcheck
from packages.connectors.spec_engine.schema import parse_spec_yaml
from packages.contracts.connector import ConnectorAccount, ConnectorStatus


async def test_healthcheck_returns_status_and_checks_scopes() -> None:
    raw = """
spec_version: "1.0"
id: ping_api
name: Ping API
base_url: https://api.example.com
auth:
  type: none
healthcheck:
  method: GET
  path: /health
  expected_status: [200]
  required_scopes: [read]
"""
    spec = parse_spec_yaml(raw)
    account_ok = ConnectorAccount(
        id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        owner_type="user",
        owner_id="01ARZ3NDEKTSV4RRFFQ69G5FAW",
        connector_id="ping_api",
        status=ConnectorStatus.active,
        scopes_granted=frozenset({"read"}),
    )
    account_missing_scope = account_ok.model_copy(
        update={"scopes_granted": frozenset()}
    )

    res_missing = await run_healthcheck(spec_file=spec, account=account_missing_scope)
    assert res_missing.ok is False

    with respx.mock(assert_all_mocked=True) as router:
        router.get("https://api.example.com/health").mock(
            return_value=httpx.Response(200, json={"ok": True})
        )
        async with httpx.AsyncClient() as raw_client:
            http_client = ConnectorHttpClient(
                connector_id="ping_api", client=raw_client
            )
            res_ok = await run_healthcheck(
                spec_file=spec, account=account_ok, http_client=http_client
            )
            assert res_ok.ok is True
            assert res_ok.status_code == 200
