"""Unit tests for packages.skills.authoring.trigger_tester."""

from __future__ import annotations

from packages.contracts.skill import SkillManifest
from packages.skills.authoring.trigger_tester import TriggerCase, run_trigger_suite


def _manifest(name: str, desc: str, triggers: list[str]) -> SkillManifest:
    return SkillManifest(
        name=name,
        description=desc,
        triggers=triggers,
        sha256="a" * 64,
    )


def test_trigger_suite_passes_accurate_matches() -> None:
    manifests = [
        _manifest(
            "pdf-extract",
            "Extract tables and text from PDF files",
            ["extract pdf", "parse pdf"],
        ),
        _manifest(
            "sql-audit",
            "Audit SQL queries for slow joins and indexes",
            ["audit sql", "slow query"],
        ),
    ]
    cases = [
        TriggerCase("Please extract pdf tables from report.pdf", "pdf-extract"),
        TriggerCase("Can you audit sql for slow query issues?", "sql-audit"),
        TriggerCase("What is the weather in Bangkok?", None),
    ]
    report = run_trigger_suite(cases, manifests, min_accuracy=1.0)
    assert report.ok is True
    assert report.accuracy == 1.0
