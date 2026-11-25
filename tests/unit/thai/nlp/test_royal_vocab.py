"""Unit tests for packages.thai.nlp.royal_vocab."""

from __future__ import annotations

from packages.thai.nlp.royal_vocab import check_royal_vocab


def test_check_royal_vocab_flags_wrong_context() -> None:
    issues = check_royal_vocab("พระมหากษัตริย์กินพระกระยาหารและนอน", require_context=True)
    found = {i.found: i.suggestion for i in issues}
    assert found["กิน"] == "เสวย"
    assert found["นอน"] == "บรรทม"
    assert check_royal_vocab("สมชายกินข้าว", require_context=True) == []
