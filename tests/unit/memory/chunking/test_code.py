"""Unit tests for AST-based CodeChunker."""

from __future__ import annotations

from packages.memory.chunking.code import CodeChunker


def test_code_chunker_splits_functions_and_falls_back_on_syntax_error() -> None:
    src = "def foo():\n    return 1\n\nclass Bar:\n    pass\n"
    chunks = CodeChunker().chunk(src, source_id="mod.py")
    assert [c.metadata["symbol"] for c in chunks] == ["foo", "Bar"]

    bad_src = "def broken(:\n    pass\n"
    fallback = CodeChunker().chunk(bad_src)
    assert len(fallback) == 1
