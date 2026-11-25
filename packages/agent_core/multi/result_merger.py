"""Multi-agent result merger with deduplication and explicit conflict tracking."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class AgentOutput:
    """Structured output produced by a single agent."""

    agent_id: str
    facts: dict[str, Any] = field(default_factory=dict)
    findings: list[str] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class MergeConflict:
    """Recorded disagreement between two or more agents on a fact or file."""

    key: str
    values_by_agent: dict[str, Any]


@dataclass(frozen=True, slots=True)
class MergedResult:
    """Combined output across agents with deduplicated findings and conflicts."""

    facts: dict[str, Any]
    findings: list[str]
    files: dict[str, str]
    conflicts: list[MergeConflict]


class ResultMerger:
    """Merges outputs from multiple agents without silently overwriting conflicts."""

    @staticmethod
    def merge(outputs: Iterable[AgentOutput]) -> MergedResult:
        """Merge facts, findings, and files, recording any conflicting values."""
        facts: dict[str, Any] = {}
        fact_sources: dict[str, dict[str, Any]] = {}
        files: dict[str, str] = {}
        file_sources: dict[str, dict[str, str]] = {}
        seen_findings: set[str] = set()
        findings: list[str] = []

        for out in outputs:
            for item in out.findings:
                normalized = item.strip()
                if normalized and normalized not in seen_findings:
                    seen_findings.add(normalized)
                    findings.append(item)

            for key, value in out.facts.items():
                fact_sources.setdefault(key, {})[out.agent_id] = value
                if key not in facts:
                    facts[key] = value

            for path, content in out.files.items():
                file_sources.setdefault(path, {})[out.agent_id] = content
                if path not in files:
                    files[path] = content

        conflicts: list[MergeConflict] = []
        for key, by_agent in fact_sources.items():
            distinct = {repr(v) for v in by_agent.values()}
            if len(distinct) > 1:
                conflicts.append(
                    MergeConflict(key=f"fact:{key}", values_by_agent=by_agent)
                )
                facts.pop(key, None)

        for path, by_agent in file_sources.items():
            if len(set(by_agent.values())) > 1:
                conflicts.append(
                    MergeConflict(key=f"file:{path}", values_by_agent=by_agent)
                )
                files.pop(path, None)

        return MergedResult(
            facts=facts,
            findings=findings,
            files=files,
            conflicts=conflicts,
        )


__all__ = ["AgentOutput", "MergeConflict", "MergedResult", "ResultMerger"]
