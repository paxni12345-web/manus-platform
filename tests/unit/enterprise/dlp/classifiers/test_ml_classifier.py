"""Unit tests for second-layer ML classifier provider policy enforcement."""

from __future__ import annotations

import pytest

from packages.enterprise.dlp.classifiers.ml_classifier import (
    MlClassificationPolicy,
    MlClassifier,
    ProviderDisallowedError,
)


def test_blocks_disallowed_provider_without_sending_data() -> None:
    called = False

    def remote_stub(text: str) -> list[tuple[str, int, int, float]]:
        nonlocal called
        called = True
        return []

    policy = MlClassificationPolicy(
        provider="openai",
        disallowed_providers=frozenset({"openai"}),
        allow_external=True,
    )
    clf = MlClassifier(policy=policy, infer_fn=remote_stub)
    with pytest.raises(ProviderDisallowedError):
        clf.classify("Confidential board minutes attached")
    assert called is False


def test_local_small_model_runs_when_allowed() -> None:
    clf = MlClassifier(MlClassificationPolicy(provider="local_small_model"))
    findings = clf.classify("Please review the board minutes before Friday.")
    assert len(findings) == 1
    assert findings[0].category == "ml_ambiguous_confidential"
