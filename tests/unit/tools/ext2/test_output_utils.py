"""Unit tests for packages.tools.ext2.output_utils."""

from __future__ import annotations

from packages.tools.ext2.output_utils import summarize_lines, truncate_output


def test_truncate_output_bounds_length_and_adds_pointer() -> None:
    raw = "x" * 500
    res = truncate_output(raw, max_chars=120, artifact_path="/workspace/out.txt")
    assert res.truncated is True
    assert res.original_chars == 500
    assert len(res.text) <= 120
    assert "/workspace/out.txt" in res.text


def test_truncate_output_passes_short_text_unchanged() -> None:
    res = truncate_output("short", max_chars=100)
    assert res.truncated is False
    assert res.text == "short"


def test_summarize_lines_omits_middle() -> None:
    text = "\n".join(f"line-{i}" for i in range(100))
    summary = summarize_lines(text, head_lines=5, tail_lines=5)
    assert "line-0" in summary
    assert "line-99" in summary
    assert "90 lines omitted" in summary
