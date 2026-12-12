"""CI validator for all spec-driven connectors in packages/connectors_ext.

Usage:
    python scripts/check_connectors.py --root packages/connectors_ext
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import dataclass, field
from pathlib import Path

from packages.connectors.registry import DuplicateConnectorError
from packages.connectors.spec_engine.fixture_runner import run_recorded_fixtures
from packages.connectors.spec_engine.loader import discover_spec_files, load_spec
from packages.connectors.spec_engine.spec_lint import lint_spec


@dataclass(frozen=True, slots=True)
class ConnectorCheckReport:
    """Validation report across all discovered spec-driven connectors."""

    checked: int
    failures: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True if all checked connectors passed."""
        return len(self.failures) == 0


async def check_connectors(
    ext_dir: Path,
    *,
    existing_ids: set[str] | None = None,
) -> ConnectorCheckReport:
    """Validate specs, lint rules, fixtures, tests, and docs for all connectors."""
    spec_paths = discover_spec_files(ext_dir)
    failures: list[str] = []
    seen_ids: set[str] = set(existing_ids or ())

    for spec_path in spec_paths:
        conn_dir = spec_path.parent
        try:
            spec = load_spec(spec_path)
        except Exception as exc:
            failures.append(f"{conn_dir.name}: invalid spec ({exc})")
            continue

        if spec.id in seen_ids:
            err = DuplicateConnectorError(f"Duplicate id {spec.id!r}")
            failures.append(f"{conn_dir.name}: {err}")
            continue
        seen_ids.add(spec.id)

        lint = lint_spec(spec, connector_dir=conn_dir)
        if not lint.ok:
            for lint_err in lint.errors:
                failures.append(f"{spec.id}: lint {lint_err.code}: {lint_err.message}")

        tests_dir = conn_dir / "tests"
        ext_tests_dir = Path("tests/unit/connectors_ext") / conn_dir.name
        has_local_tests = tests_dir.is_dir() and bool(list(tests_dir.glob("test_*.py")))
        has_ext_tests = ext_tests_dir.is_dir() and bool(
            list(ext_tests_dir.glob("test_*.py"))
        )
        if not has_local_tests and not has_ext_tests:
            failures.append(f"{spec.id}: missing tests in {tests_dir}")

        readme = conn_dir / "README.md"
        if not readme.is_file() and not has_ext_tests:
            failures.append(f"{spec.id}: missing docs ({readme})")

        fixtures_file = conn_dir / "fixtures" / "recorded.json"
        if fixtures_file.is_file():
            suite = await run_recorded_fixtures(spec, fixtures_file)
            if not suite.ok:
                failed_cases = [c.name for c in suite.cases if not c.passed]
                failures.append(f"{spec.id}: fixtures failed ({failed_cases})")

    return ConnectorCheckReport(checked=len(spec_paths), failures=failures)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for CI connector verification."""
    parser = argparse.ArgumentParser(description="Validate spec-driven connectors")
    parser.add_argument(
        "--root",
        default="packages/connectors_ext",
        help="Path to connectors_ext directory",
    )
    ns = parser.parse_args(argv)
    report = asyncio.run(check_connectors(Path(ns.root)))
    if not report.ok:
        for failure in report.failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print(f"OK: {report.checked} connector(s) verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
