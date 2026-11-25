"""Unit tests for packages.skills.catalog.embedding_index."""

from __future__ import annotations

from packages.skills.catalog.embedding_index import SkillEmbeddingIndex


def test_embedding_index_searches_thai_and_english() -> None:
    idx = SkillEmbeddingIndex()
    idx.add("thai-tax", "คำนวณภาษีมูลค่าเพิ่ม VAT 7% และภาษีหัก ณ ที่จ่าย")
    idx.add("docker-ops", "Build and inspect Docker containers and Compose stacks")

    thai_hits = idx.search("คำนวณภาษีหัก ณ ที่จ่าย", top_k=2)
    assert thai_hits[0][0] == "thai-tax"
    assert thai_hits[0][1] > thai_hits[1][1]

    eng_hits = idx.search("inspect Docker containers", top_k=2)
    assert eng_hits[0][0] == "docker-ops"
    assert eng_hits[0][1] > eng_hits[1][1]
