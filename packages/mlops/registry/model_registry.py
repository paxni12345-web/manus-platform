"""Model registry tracking versions, lineage, eval scores, and lifecycle status."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class ModelStatus(StrEnum):
    staging = "staging"
    shadow = "shadow"
    canary = "canary"
    production = "production"
    archived = "archived"


@dataclass(frozen=True, slots=True)
class ModelRecord:
    name: str
    version: str
    lineage: str
    eval_scores: dict[str, float] = field(default_factory=dict)
    status: ModelStatus = ModelStatus.staging


class ModelRegistry:
    """In-memory registry for versioned models with lineage and eval scores."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], ModelRecord] = {}

    def register(self, record: ModelRecord) -> ModelRecord:
        key = (record.name, record.version)
        if key in self._records:
            raise ValueError(f"Model {record.name}:{record.version} already registered")
        self._records[key] = record
        return record

    def get(self, name: str, version: str) -> ModelRecord:
        key = (name, version)
        if key not in self._records:
            raise KeyError(f"Model {name}:{version} not found")
        return self._records[key]

    def set_status(self, name: str, version: str, status: ModelStatus) -> ModelRecord:
        current = self.get(name, version)
        updated = ModelRecord(
            name=current.name,
            version=current.version,
            lineage=current.lineage,
            eval_scores=dict(current.eval_scores),
            status=status,
        )
        self._records[(name, version)] = updated
        return updated

    def list_versions(self, name: str) -> list[ModelRecord]:
        return [r for (m_name, _), r in self._records.items() if m_name == name]
