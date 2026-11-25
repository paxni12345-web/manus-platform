"""Unit tests for CustomLexiconStore."""

from __future__ import annotations

from packages.realtime.stt.lexicon import CustomLexiconStore


def test_custom_lexicon_boost_and_postprocess() -> None:
    store = CustomLexiconStore()
    store.add_term("org-1", "ManusAI", aliases=("มานัสเอไอ", "manus ai"))
    store.add_term("org-1", "SiamTech", user_id="u-1", aliases=("สยามเทค",))

    terms = store.get_terms("org-1", user_id="u-1")
    assert "ManusAI" in terms
    assert "SiamTech" in terms

    # Other user sees org terms only.
    assert store.get_terms("org-1", user_id="u-2") == ("ManusAI",)

    cleaned = store.apply_postprocess(
        "สวัสดี มานัสเอไอ จาก สยามเทค", org_id="org-1", user_id="u-1"
    )
    assert cleaned == "สวัสดี ManusAI จาก SiamTech"
