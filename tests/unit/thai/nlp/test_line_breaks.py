"""Unit tests for packages.thai.nlp.line_breaks."""

from __future__ import annotations

from packages.thai.nlp.line_breaks import wrap_thai_lines


def test_wrap_thai_lines_does_not_split_words() -> None:
    text = "กรุงเทพมหานครเป็นเมืองหลวงของประเทศไทย"
    lines = wrap_thai_lines(text, max_width=20)
    assert len(lines) >= 2
    assert all(len(line) <= 20 for line in lines)
    assert "".join(lines) == text
    assert "กรุงเทพมหานคร" in lines[0]
