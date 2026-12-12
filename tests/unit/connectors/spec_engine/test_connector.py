"""Unit tests for SpecConnector tool generation and execution."""

from __future__ import annotations

import httpx
import respx

from packages.connectors.base import Connector
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.spec_engine.auth_strategies import VaultAuthStore
from packages.connectors.spec_engine.connector import SpecConnector
from packages.connectors.spec_engine.schema import parse_spec_yaml
from packages.connectors.vault import EnvelopeVault
from packages.contracts.connector import ConnectorAccount
from packages.contracts.tool import RiskLevel

_ACCOUNT = ConnectorAccount(
    id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
    owner_type="user",
    owner_id="01ARZ3NDEKTSV4RRFFQ69G5FAW",
    connector_id="todoist",
    scopes_granted=frozenset({"data:read", "data:write"}),
)


async def test_spec_connector_builds_tools_and_executes() -> None:
    raw = """
spec_version: "1.0"
id: todoist
name: Todoist
base_url: https://api.todoist.com
auth:
  type: bot_token
  scopes: [data:read, data:write]
tools:
  - name: list_tasks
    description: List tasks
    method: GET
    path: /rest/v2/tasks
    required_scopes: [data:read]
    response:
      fields:
        id: id
        content: content
  - name: create_task
    description: Create task
    method: POST
    path: /rest/v2/tasks
    risk: medium
    requires_approval: true
    required_scopes: [data:write]
"""
    spec_file = parse_spec_yaml(raw)
    vault = EnvelopeVault(
        master_keys={"k1": b"unit-test-master-key-32-bytes-01"},
        active_key_id="k1",
    )
    auth_store = VaultAuthStore(vault)
    auth_store.store_secret(_ACCOUNT.id, {"token": "secret-tok"})

    with respx.mock(assert_all_mocked=True) as router:
        router.get("https://api.todoist.com/rest/v2/tasks").mock(
            return_value=httpx.Response(
                200, json=[{"id": "1", "content": "Buy milk", "extra": 99}]
            )
        )
        async with httpx.AsyncClient() as raw_client:
            http_client = ConnectorHttpClient(connector_id="todoist", client=raw_client)
            connector = SpecConnector(
                spec_file, auth_store=auth_store, http_client=http_client
            )
            assert isinstance(connector, Connector)
            assert connector.spec.id == "todoist"

            tools = connector.tools(_ACCOUNT)
            assert [t.name for t in tools] == ["list_tasks", "create_task"]
            assert tools[0].risk == RiskLevel.low
            assert tools[0].is_read_only is True
            assert tools[1].risk == RiskLevel.medium
            assert tools[1].is_read_only is False

            assert tools[0].handler is not None
            output = await tools[0].handler({})
            assert (
                '<tool_result untrusted="true" source="connector:todoist:list_tasks">'
                in output
            )
            assert "Buy milk" in output
            assert "extra" not in output


async def test_spec_connector_db_tool_proxy_dry_run_and_prod_guard(
    monkeypatch: object,
) -> None:
    import pytest

    raw = """
spec_version: "1.0"
id: pg_ro
name: Postgres RO
mode: db
auth:
  type: none
db:
  engine: postgres
  proxy_url: https://proxy.example.com/v1/query
tools:
  - name: query_users
    description: Query users
    mode: db
    sql_template: "SELECT id FROM users"
"""
    spec_file = parse_spec_yaml(raw)
    with respx.mock(assert_all_mocked=True) as router:
        router.post("https://proxy.example.com/v1/query").mock(
            return_value=httpx.Response(200, json={"rows": [{"id": 7}]})
        )
        async with httpx.AsyncClient() as raw_client:
            http_client = ConnectorHttpClient(connector_id="pg_ro", client=raw_client)
            conn = SpecConnector(spec_file, http_client=http_client)
            out = await conn.tools(_ACCOUNT)[0].handler({})
            assert '"id": 7' in out

    default_yaml = raw.replace("  proxy_url: https://proxy.example.com/v1/query\n", "")
    default_spec = parse_spec_yaml(default_yaml)
    offline_conn = SpecConnector(default_spec)
    dry_out = await offline_conn.tools(_ACCOUNT)[0].handler({})
    assert "https://db-proxy.internal/v1/query" in dry_out

    monkeypatch.setenv("APP_ENV", "production")  # type: ignore[attr-defined]
    with pytest.raises(ValueError, match="production"):
        await offline_conn.tools(_ACCOUNT)[0].handler({})
