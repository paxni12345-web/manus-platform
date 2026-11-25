"""Runnable example: chunk markdown documents for knowledge-base import."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    """Chunked document segment ready for embedding/indexing."""

    source: str
    index: int
    content: str


def chunk_text(source: str, text: str, *, max_chars: int = 400) -> list[DocumentChunk]:
    """Split text into bounded chunks on paragraph boundaries."""
    chunks: list[DocumentChunk] = []
    buffer: list[str] = []
    current_len = 0

    for para in text.split("\n\n"):
        clean = para.strip()
        if not clean:
            continue
        if current_len + len(clean) + 2 > max_chars and buffer:
            chunks.append(DocumentChunk(source, len(chunks), "\n\n".join(buffer)))
            buffer = []
            current_len = 0
        buffer.append(clean)
        current_len += len(clean) + 2

    if buffer:
        chunks.append(DocumentChunk(source, len(chunks), "\n\n".join(buffer)))
    return chunks


def main() -> None:
    """Demonstrate document chunking for knowledge base ingestion."""
    sample = (
        "Section 1: Overview.\n\n"
        "Section 2: Thai VAT 7% policy.\n\n"
        "Section 3: Approval rules."
    )
    chunks = chunk_text("tax-policy.md", sample, max_chars=50)
    print(f"Produced {len(chunks)} chunks.")


if __name__ == "__main__":
    main()
