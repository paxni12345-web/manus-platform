"""Internal Hugging Face dataset formatter (private org only by default)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from packages.mlops.datasets.export_jsonl import export_jsonl


class PublicUploadBlockedError(PermissionError):
    """Raised when attempting a public HF upload without explicit opt-in."""


@dataclass(frozen=True, slots=True)
class HfExportConfig:
    """Configuration for Hugging Face datasets export."""

    repo_id: str
    org_namespace: str = "internal-org"
    private: bool = True
    allow_public: bool = False


@dataclass(frozen=True, slots=True)
class HfExportResult:
    """Serialized HF dataset bundle (data JSONL + dataset_info.json)."""

    repo_id: str
    private: bool
    data_jsonl: str
    dataset_info_json: str
    row_count: int


def export_hf_dataset(
    rows: tuple[dict[str, Any], ...],
    *,
    config: HfExportConfig,
) -> HfExportResult:
    """Export dataset in HF-compatible layout; block public uploads by default."""
    if (not config.private or config.allow_public) and not (
        config.allow_public and not config.private
    ):
        raise PublicUploadBlockedError(
            "Public HF upload requires explicit private=False and allow_public=True"
        )
    if not config.private and not config.allow_public:
        raise PublicUploadBlockedError(
            "Public Hugging Face upload is blocked by default"
        )
    if config.private and not config.repo_id.startswith(f"{config.org_namespace}/"):
        raise ValueError(
            f"Private export repo_id must reside under {config.org_namespace!r}"
        )

    jsonl = export_jsonl(rows)
    info = json.dumps(
        {
            "repo_id": config.repo_id,
            "private": config.private,
            "num_rows": len(rows),
            "splits": {"train": {"num_examples": len(rows)}},
        },
        sort_keys=True,
        indent=2,
    )
    return HfExportResult(
        repo_id=config.repo_id,
        private=config.private,
        data_jsonl=jsonl,
        dataset_info_json=info,
        row_count=len(rows),
    )
