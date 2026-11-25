"""CI validator for ext2 tools: unique names, valid risk, descriptions, and tests.

Usage:
    python scripts/check_tools_ext2.py --root packages/tools/ext2
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from packages.contracts.tool import RiskLevel
from packages.tools.ext2.base import (
    Ext2Tool,
    RiskPolicyEntry,
    RiskPolicyError,
    validate_risk_policy,
)


@dataclass(frozen=True, slots=True)
class ToolsCheckReport:
    """Validation report across discovered ext2 tools."""

    checked: int
    failures: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True when all checks passed."""
        return len(self.failures) == 0


def _find_matching_test(
    tool_file: Path,
    root_dir: Path,
    tests_root: Path | None,
) -> Path | None:
    rel = tool_file.relative_to(root_dir)
    test_name = f"test_{tool_file.name}"
    candidates = [tool_file.parent / "tests" / test_name]
    if tests_root is not None:
        candidates.append(tests_root / rel.parent / test_name)
        candidates.append(tests_root / test_name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def check_tools_ext2(
    root_dir: Path,
    *,
    tests_root: Path | None = None,
    expected_risk_table: Mapping[str, RiskPolicyEntry | RiskLevel] | None = None,
) -> ToolsCheckReport:
    """Validate ext2 tool modules under root_dir for names, risk, docs, and tests."""
    if not root_dir.exists() or not root_dir.is_dir():
        return ToolsCheckReport(checked=0, failures=[])

    failures: list[str] = []
    seen_names: set[str] = set()
    checked = 0

    for py_file in sorted(root_dir.rglob("*.py")):
        if py_file.name.startswith("_") or py_file.name.startswith("test_"):
            continue
        if "tests" in py_file.parts:
            continue

        rel_mod = py_file.relative_to(root_dir).with_suffix("")
        mod_name = "check_ext2_" + "_".join(rel_mod.parts)
        spec = importlib.util.spec_from_file_location(mod_name, py_file)
        if spec is None or spec.loader is None:
            failures.append(f"{py_file}: unable to load module spec")
            continue
        module = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = module
        try:
            spec.loader.exec_module(module)
        except Exception as exc:
            failures.append(f"{py_file}: import error ({exc})")
            continue

        tool_classes = [
            obj
            for _, obj in inspect.getmembers(module, inspect.isclass)
            if issubclass(obj, Ext2Tool)
            and obj is not Ext2Tool
            and obj.__module__ == module.__name__
        ]
        if not tool_classes:
            continue

        for cls in tool_classes:
            checked += 1
            try:
                instance = cls()
                tool_spec = instance.spec()
            except Exception as exc:
                failures.append(f"{py_file} ({cls.__name__}): {exc}")
                continue

            if tool_spec.name in seen_names:
                failures.append(f"{py_file}: duplicate tool name {tool_spec.name!r}")
            seen_names.add(tool_spec.name)

            if tool_spec.risk not in set(RiskLevel):
                failures.append(
                    f"{tool_spec.name}: invalid risk level {tool_spec.risk!r}"
                )

            if not tool_spec.description.strip():
                failures.append(f"{tool_spec.name}: empty description")

            try:
                validate_risk_policy(
                    tool_spec.name,
                    tool_spec.risk,
                    tool_spec.read_only,
                    expected_risk_table,
                )
            except RiskPolicyError as exc:
                failures.append(f"{tool_spec.name}: {exc}")

            if _find_matching_test(py_file, root_dir, tests_root) is None:
                failures.append(
                    f"{tool_spec.name}: missing unit test for {py_file.name}"
                )

    return ToolsCheckReport(checked=checked, failures=failures)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for CI ext2 tool verification."""
    parser = argparse.ArgumentParser(description="Validate ext2 tools")
    parser.add_argument(
        "--root",
        default="packages/tools/ext2",
        help="Root directory of ext2 tools",
    )
    parser.add_argument(
        "--tests-root",
        default="tests/unit/tools/ext2",
        help="Root directory of ext2 unit tests",
    )
    ns = parser.parse_args(argv)
    report = check_tools_ext2(Path(ns.root), tests_root=Path(ns.tests_root))
    if not report.ok:
        for failure in report.failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print(f"OK: {report.checked} ext2 tool(s) verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
