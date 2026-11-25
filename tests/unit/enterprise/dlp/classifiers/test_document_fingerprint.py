"""Unit tests for document fingerprint (shingles) classifier."""

from __future__ import annotations

from packages.enterprise.dlp.classifiers.document_fingerprint import (
    DocumentFingerprintClassifier,
)


def test_detects_partial_copy_of_registered_document() -> None:
    clf = DocumentFingerprintClassifier(shingle_size=4, min_matching_shingles=2)
    secret_doc = (
        "Project Phoenix Q4 acquisition strategy targets three regional cloud "
        "providers with confidential valuation multiples and board approval."
    )
    count = clf.register_document("phoenix_memo", secret_doc)
    assert count > 5

    excerpt = (
        "Someone pasted: acquisition strategy targets three regional cloud "
        "providers in an external chat."
    )
    findings = clf.classify(excerpt)
    assert len(findings) == 1
    assert findings[0].category == "doc_fingerprint:phoenix_memo"

    unrelated = "The weather in Bangkok is sunny and warm today."
    assert clf.classify(unrelated) == []
