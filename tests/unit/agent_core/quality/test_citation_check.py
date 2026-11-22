"""Unit tests for packages/agent_core/quality/citation_check.py."""

from __future__ import annotations

from packages.agent_core.quality.citation_check import check_citations


def test_citation_check_flags_uncited_claims_and_unknown_urls() -> None:
    bad = "Revenue grew 45% in 2025. See https://unrecorded.example/post."
    res = check_citations(bad, recorded_urls=["https://verified.example/doc"])
    assert res.ok is False
    assert len(res.uncited_claims) == 1
    assert res.unknown_urls == ["https://unrecorded.example/post"]

    good = "Revenue grew 45% in 2025 [1] per https://verified.example/doc."
    res_ok = check_citations(good, recorded_urls=["https://verified.example/doc"])
    assert res_ok.ok is True
