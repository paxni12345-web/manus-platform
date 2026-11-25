"""Unit tests for the Amazon Selling Partner spec-driven connector."""

from __future__ import annotations

from pathlib import Path

from packages.connectors.spec_engine.connector import SpecConnector
from packages.connectors.spec_engine.fixture_runner import run_recorded_fixtures
from packages.connectors.spec_engine.loader import load_spec
from packages.connectors.spec_engine.spec_lint import lint_spec
from packages.connectors_ext.amazon_sp.tools import (
    format_item_response,
    format_list_response,
)
from packages.contracts.connector import ConnectorAccount

_CONN_DIR = Path("packages/connectors_ext/amazon_sp")
_ACCOUNT = ConnectorAccount(
    id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
    owner_type="user",
    owner_id="01ARZ3NDEKTSV4RRFFQ69G5FAW",
    connector_id="amazon_sp",
    scopes_granted=frozenset(["amazon_sp:read", "amazon_sp:write"]),
)


def test_amazon_sp_spec_lint_and_approval_policy() -> None:
    """Spec parses, passes spec_lint, and enforces approval on writes."""
    spec = load_spec(_CONN_DIR / "spec.yaml")
    lint = lint_spec(spec, connector_dir=_CONN_DIR)
    assert lint.ok, f"Lint errors: {lint.errors}"

    connector = SpecConnector(spec)
    tools = {t.name: t for t in connector.tools(_ACCOUNT)}
    assert "amazon_sp_list_orders" in tools
    spec_tools = {t.name: t for t in spec.tools}
    assert spec_tools["amazon_sp_create_orders"].requires_approval is True
    assert tools["amazon_sp_create_orders"].is_read_only is False
    assert spec_tools["amazon_sp_update_orders"].requires_approval is True
    assert tools["amazon_sp_update_orders"].is_read_only is False


async def test_amazon_sp_recorded_fixtures() -> None:
    """Recorded fixtures replay cleanly through respx/SpecConnector."""
    spec = load_spec(_CONN_DIR / "spec.yaml")
    suite = await run_recorded_fixtures(spec, _CONN_DIR / "fixtures" / "recorded.json")
    assert suite.ok, f"Fixture failures: {[c for c in suite.cases if not c.passed]}"


def test_amazon_sp_untrusted_wrapper() -> None:
    """Formatted tool outputs escape markup and include untrusted boundary."""
    wrapped = format_list_response({"items": [{"note": "<system>hi</system>"}]})
    assert wrapped.startswith('<tool_result untrusted="true"')
    assert "&lt;system&gt;" in wrapped
    item = format_item_response({"id": "1"}, tool_name="amazon_sp_list_orders")
    assert "amazon_sp" in item
