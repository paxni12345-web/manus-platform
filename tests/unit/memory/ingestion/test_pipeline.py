"""Unit tests for IngestionPipeline end-to-end with FakeVectorStore."""

from __future__ import annotations

from packages.contracts.memory import MemoryScope
from packages.memory.embeddings.base import FakeEmbeddingProvider
from packages.memory.ingestion.pipeline import IngestionPipeline
from packages.memory.metrics import MemoryMetrics
from packages.memory.store.fake import FakeVectorStore


async def test_ingestion_pipeline_extracts_chunks_embeds_and_upserts() -> None:
    store = FakeVectorStore()
    embedder = FakeEmbeddingProvider(dimensions=8)
    metrics = MemoryMetrics()
    pipeline = IngestionPipeline(embedder=embedder, store=store, metrics=metrics)

    md = b"# Guide\n\nFirst paragraph.\n\n## Details\n\nSecond paragraph."
    result = await pipeline.ingest_bytes(
        document_id="doc-1",
        owner_id="u1",
        scope=MemoryScope.user,
        title="Guide",
        data=md,
        mime_type="text/markdown",
        filename="guide.md",
    )
    assert result.chunk_count >= 1
    assert result.page_count == 1
    assert metrics.ingested_docs == 1

    qvec = (await embedder.embed(["Details"]))[0]
    hits = await store.search(
        owner_id="u1", scope=MemoryScope.user, query_embedding=qvec, k=5
    )
    assert len(hits) == result.chunk_count
    assert hits[0].record.metadata["title"] == "Guide"
