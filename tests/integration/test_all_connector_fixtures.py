"""Integration test running lint_spec + recorded fixtures for all connectors_ext specs.

Target: packages/connectors_ext/*/spec.yaml and fixtures/recorded.json.
Constraints: Pure offline via respx; asserts stripe has zero write tools; <= 120 LOC.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.connectors.spec_engine.fixture_runner import run_recorded_fixtures
from packages.connectors.spec_engine.loader import discover_spec_files, load_spec
from packages.connectors.spec_engine.spec_lint import lint_spec

_REPO_ROOT = Path(__file__).resolve().parents[2]
_EXT_DIR = _REPO_ROOT / "packages" / "connectors_ext"


@pytest.mark.asyncio
async def test_all_connector_fixtures_and_lint() -> None:
    """Every spec in packages/connectors_ext passes lint_spec and recorded fixtures."""
    spec_files = discover_spec_files(_EXT_DIR)
    assert len(spec_files) >= 1, "Expected at least one spec in packages/connectors_ext"

    for spec_path in spec_files:
        spec = load_spec(spec_path)
        connector_dir = spec_path.parent
        lint_res = lint_spec(spec, connector_dir=connector_dir)
        assert lint_res.ok, f"Lint failed for {spec.id}: {lint_res.errors}"

        if spec.id == "stripe":
            write_tools = [
                t.name
                for t in spec.tools
                if t.risk in {"medium", "high"}
                or t.method.upper() not in {"GET", "HEAD", "OPTIONS"}
            ]
            assert write_tools == [], f"Stripe has write tools: {write_tools}"

        recorded_path = connector_dir / "fixtures" / "recorded.json"
        assert recorded_path.is_file(), f"Missing {recorded_path}"
        suite_res = await run_recorded_fixtures(spec, recorded_path)
        assert suite_res.ok, (
            f"Fixture suite failed for {spec.id}: "
            f"{[(c.name, c.detail) for c in suite_res.cases if not c.passed]}"
        )
