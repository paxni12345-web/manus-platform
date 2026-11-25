"""Second-layer ML/LLM classifier with strict disallowed-provider enforcement."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match


class ProviderDisallowedError(PermissionError):
    """Raised when attempting to route DLP text to a disallowed ML/LLM provider."""


@dataclass(frozen=True, slots=True)
class MlClassificationPolicy:
    """Org policy controlling which ML/LLM providers may receive second-layer text."""

    provider: str = "local_small_model"
    disallowed_providers: frozenset[str] = frozenset()
    allow_external: bool = False


class MlClassifier:
    """Second-layer classifier respecting org provider restrictions."""

    def __init__(
        self,
        policy: MlClassificationPolicy | None = None,
        infer_fn: Callable[[str], list[tuple[str, int, int, float]]] | None = None,
    ) -> None:
        self._policy = policy or MlClassificationPolicy()
        self._infer_fn = infer_fn

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Run second-layer classification if the configured provider is permitted."""
        if self._policy.provider in self._policy.disallowed_providers:
            raise ProviderDisallowedError(
                f"Provider '{self._policy.provider}' is disallowed by org DLP policy"
            )
        if (
            not self._policy.allow_external
            and self._policy.provider != "local_small_model"
        ):
            raise ProviderDisallowedError(
                f"External provider '{self._policy.provider}' is blocked by policy"
            )

        if self._infer_fn is not None:
            raw_preds = self._infer_fn(text)
            return [
                make_match(cat, text, s, e, severity="medium", confidence=conf)
                for cat, s, e, conf in raw_preds
                if 0 <= s <= e <= len(text)
            ]

        # Offline heuristic fallback for ambiguous insider/HR/strategy text.
        lowered = text.lower()
        markers = ("board minutes", "layoff list", "disciplinary", "salary band")
        matches: list[ClassifierMatch] = []
        for marker in markers:
            idx = lowered.find(marker)
            if idx != -1:
                matches.append(
                    make_match(
                        "ml_ambiguous_confidential",
                        text,
                        idx,
                        idx + len(marker),
                        severity="medium",
                        confidence=0.75,
                    )
                )
        return matches


__all__ = ["MlClassificationPolicy", "MlClassifier", "ProviderDisallowedError"]
