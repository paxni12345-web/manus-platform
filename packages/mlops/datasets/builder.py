"""Deterministic versioned dataset builder (filter -> transform -> dedupe -> split)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.mlops import ConsentScope, DatasetSpec
from packages.mlops.datasets.decontaminate import Decontaminator
from packages.mlops.datasets.dedupe import ExactAndMinHashDeduplicator
from packages.mlops.datasets.quality_filter import (
    QualityCandidate,
    QualityCriteria,
    QualityFilter,
)
from packages.mlops.datasets.splitter import DatasetSplits, UserGroupedSplitter


@dataclass(frozen=True, slots=True)
class DatasetRecipe:
    """Declarative recipe controlling dataset assembly."""

    name: str
    version: str
    seed: int = 42
    created_by: str = "mlops-pipeline"
    quality: QualityCriteria = field(default_factory=QualityCriteria)
    dedupe_threshold: float = 0.85
    train_ratio: float = 0.8
    val_ratio: float = 0.1
    test_ratio: float = 0.1
    allowed_scopes: tuple[ConsentScope, ...] = (ConsentScope.training_redacted,)


@dataclass(frozen=True, slots=True)
class DatasetItem:
    """Normalized candidate item entering the dataset builder."""

    item_id: str
    owner_hash: str
    text: str
    language: str
    is_complete: bool
    judge_score: float
    consent_scope: ConsentScope
    payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class BuiltDataset:
    """Versioned, deterministically split dataset with fingerprint."""

    spec: DatasetSpec
    splits: DatasetSplits[DatasetItem]
    fingerprint: str


class DatasetBuilder:
    """Assembles reproducible datasets from normalized trajectory items."""

    def build(
        self,
        *,
        items: tuple[DatasetItem, ...],
        recipe: DatasetRecipe,
        eval_texts: tuple[str, ...] = (),
    ) -> BuiltDataset:
        """Filter, decontaminate, deduplicate, and split deterministically."""
        consented = [
            it
            for it in items
            if it.consent_scope != ConsentScope.none
            and it.consent_scope in recipe.allowed_scopes
        ]
        # Sort canonically by item_id so input order does not alter seed determinism.
        ordered = tuple(sorted(consented, key=lambda x: x.item_id))

        q_filter = QualityFilter(recipe.quality)
        q_report = q_filter.filter(
            tuple(
                QualityCandidate(
                    item=it,
                    text=it.text,
                    language=it.language,
                    is_complete=it.is_complete,
                    judge_score=it.judge_score,
                )
                for it in ordered
            )
        )

        decontam = Decontaminator()
        d_report = decontam.decontaminate(
            q_report.kept, eval_texts, text_fn=lambda x: x.text
        )

        deduper = ExactAndMinHashDeduplicator(
            similarity_threshold=recipe.dedupe_threshold
        )
        deduped = deduper.deduplicate(d_report.clean_items, text_fn=lambda x: x.text)

        splitter = UserGroupedSplitter(
            train_ratio=recipe.train_ratio,
            val_ratio=recipe.val_ratio,
            test_ratio=recipe.test_ratio,
            seed=recipe.seed,
        )
        splits = splitter.split(deduped.items, group_fn=lambda x: x.owner_hash)

        fingerprint = self._fingerprint(recipe, splits)
        spec = DatasetSpec(
            name=recipe.name,
            version=recipe.version,
            recipe={
                "seed": recipe.seed,
                "dedupe_threshold": recipe.dedupe_threshold,
                "fingerprint": fingerprint,
                "columns": ["item_id", "owner_hash", "text", "language"],
            },
            card_key=f"cards/{recipe.name}/{recipe.version}/card.md",
            row_count=len(deduped.items),
            created_by=recipe.created_by,
        )
        return BuiltDataset(spec=spec, splits=splits, fingerprint=fingerprint)

    @staticmethod
    def _fingerprint(recipe: DatasetRecipe, splits: DatasetSplits[DatasetItem]) -> str:
        data = {
            "version": recipe.version,
            "seed": recipe.seed,
            "train": [x.item_id for x in splits.train],
            "val": [x.item_id for x in splits.val],
            "test": [x.item_id for x in splits.test],
        }
        raw = json.dumps(data, sort_keys=True).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()
