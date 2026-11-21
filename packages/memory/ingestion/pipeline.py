"""Resumable document ingestion pipeline: extract -> chunk -> dedupe -> embed -> upsert.

Callers: ingestion worker, MemoryService, and unit tests.
Constraints: Attaches page numbers and title metadata for Citation building.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from packages.contracts.common import new_ulid
from packages.contracts.memory import MemoryScope
from packages.memory.chunking.base import Chunker, TextChunk
from packages.memory.chunking.code import CodeChunker
from packages.memory.chunking.markdown import MarkdownChunker
from packages.memory.chunking.table import TableChunker
from packages.memory.chunking.text import ThaiTextChunker
from packages.memory.embeddings.base import EmbeddingProvider
from packages.memory.ingestion.dedupe import compute_content_hash, deduplicate_chunks
from packages.memory.ingestion.extractors import extract_document_pages
from packages.memory.metrics import MemoryMetrics
from packages.memory.store.base import VectorRecord, VectorStore


@dataclass(frozen=True, slots=True)
class IngestionResult:
    """Outcome summary of ingesting a document into the vector store."""

    document_id: str
    content_hash: str
    chunk_count: int
    page_count: int


def _select_chunker(mime_type: str, filename: str) -> Chunker:
    lower_mime = mime_type.lower()
    lower_name = filename.lower()
    if lower_mime == "text/markdown" or lower_name.endswith(".md"):
        return MarkdownChunker()
    if lower_mime == "text/csv" or lower_name.endswith(".csv"):
        return TableChunker()
    if lower_name.endswith(".py"):
        return CodeChunker()
    return ThaiTextChunker()


class IngestionPipeline:
    """Orchestrates extraction, chunking, embedding, and VectorStore upsert."""

    def __init__(
        self,
        *,
        embedder: EmbeddingProvider,
        store: VectorStore,
        metrics: MemoryMetrics | None = None,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._metrics = metrics

    async def ingest_bytes(
        self,
        *,
        document_id: str,
        owner_id: str,
        scope: MemoryScope,
        title: str,
        data: bytes,
        mime_type: str = "text/plain",
        filename: str = "",
    ) -> IngestionResult:
        """Extract, chunk, deduplicate, embed, and upsert document bytes."""
        start = time.perf_counter()
        content_hash = compute_content_hash(data)
        pages = extract_document_pages(data, mime_type=mime_type, filename=filename)
        chunker = _select_chunker(mime_type, filename)

        all_chunks: list[TextChunk] = []
        for page in pages:
            for ch in chunker.chunk(page.text, source_id=document_id):
                meta = {
                    **ch.metadata,
                    "title": title,
                    "page": page.page_number,
                    "content_hash": content_hash,
                }
                all_chunks.append(
                    TextChunk(ordinal=len(all_chunks), text=ch.text, metadata=meta)
                )

        unique_chunks = deduplicate_chunks(all_chunks)
        if unique_chunks:
            vectors = await self._embedder.embed([c.text for c in unique_chunks])
            records = [
                VectorRecord(
                    id=new_ulid(),
                    owner_id=owner_id,
                    scope=scope,
                    source_id=document_id,
                    text=chunk.text,
                    embedding=vec,
                    metadata=chunk.metadata,
                )
                for chunk, vec in zip(unique_chunks, vectors, strict=True)
            ]
            await self._store.upsert(records)

        if self._metrics is not None:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self._metrics.record_ingest(
                chunks=len(unique_chunks), elapsed_ms=elapsed_ms
            )

        return IngestionResult(
            document_id=document_id,
            content_hash=content_hash,
            chunk_count=len(unique_chunks),
            page_count=len(pages),
        )


__all__ = ["IngestionPipeline", "IngestionResult"]
