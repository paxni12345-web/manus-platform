"""Unit tests for package/skill typosquatting detector."""

from __future__ import annotations

from packages.security.ext2.supply_chain.typosquat import detect_typosquat


def test_typosquat_catches_lookalikes_and_allows_exact_matches() -> None:
    known = ["pydantic", "requests", "mcp-filesystem"]
    assert detect_typosquat("pydantic", known) is None

    hit1 = detect_typosquat("pydentic", known)
    assert hit1 is not None
    assert hit1.similar_to == "pydantic"

    hit2 = detect_typosquat("reqeusts", known)
    assert hit2 is not None
    assert hit2.similar_to == "requests"

    assert detect_typosquat("completely-unrelated-pkg", known) is None
