"""Dataset card generator capturing provenance, consent, limits, and filters."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.mlops import ConsentScope
from packages.mlops.datasets.stats import DatasetStats


@dataclass(frozen=True, slots=True)
class DatasetCard:
    """Structured governance card for a versioned dataset."""

    name: str
    version: str
    provenance: str
    consent_scopes: tuple[ConsentScope, ...]
    filters_applied: tuple[str, ...]
    limitations: tuple[str, ...]
    stats: DatasetStats

    def to_markdown(self) -> str:
        """Render the dataset card as a Markdown document."""
        scopes = ", ".join(s.value for s in self.consent_scopes)
        filters = "\n".join(f"- {f}" for f in self.filters_applied) or "- None"
        limits = "\n".join(f"- {lim}" for lim in self.limitations) or "- None"
        return (
            f"# Dataset Card: {self.name} ({self.version})\n\n"
            f"## Provenance\n{self.provenance}\n\n"
            f"## Consent\nAllowed scopes: {scopes}\n\n"
            f"## Filters Applied\n{filters}\n\n"
            f"## Limitations\n{limits}\n\n"
            f"## Statistics\n"
            f"- Total rows: {self.stats.total_rows}\n"
            f"- Avg length: {self.stats.avg_length:.1f}\n"
            f"- Languages: {self.stats.language_counts}\n"
        )


def generate_dataset_card(
    *,
    name: str,
    version: str,
    provenance: str,
    consent_scopes: tuple[ConsentScope, ...],
    filters_applied: tuple[str, ...],
    limitations: tuple[str, ...],
    stats: DatasetStats,
) -> DatasetCard:
    """Validate required governance fields and build a DatasetCard."""
    if not provenance.strip():
        raise ValueError("Dataset card requires non-empty provenance")
    if not consent_scopes or ConsentScope.none in consent_scopes:
        raise ValueError("Dataset card requires explicit non-none consent scopes")
    if not limitations:
        raise ValueError("Dataset card requires at least one documented limitation")
    return DatasetCard(
        name=name,
        version=version,
        provenance=provenance,
        consent_scopes=consent_scopes,
        filters_applied=filters_applied,
        limitations=limitations,
        stats=stats,
    )
