"""MemoryService facade orchestrating access control, policy, ingestion, and search.

Callers: API memory/knowledge routers, worker ingestion, and ToolContext DI.
Constraints: Enforces ScopeContext ownership, policy checks, and injection guard.
"""

from __future__ import annotations

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.memory import (
    MemoryItem,
    MemoryKind,
    MemoryQuery,
    MemoryScope,
    MemorySensitivity,
    RetrievedChunk,
)
from packages.memory.access_control import MemoryAction, check_memory_access
from packages.memory.embeddings.base import EmbeddingProvider, FakeEmbeddingProvider
from packages.memory.ingestion.pipeline import IngestionPipeline, IngestionResult
from packages.memory.metrics import MemoryMetrics
from packages.memory.retrieval.bm25 import BM25Document, BM25Index
from packages.memory.retrieval.rerank import LexicalOverlapReranker
from packages.memory.retrieval.retriever import HybridRetriever
from packages.memory.scopes import ScopeContext
from packages.memory.store.base import VectorRecord, VectorStore
from packages.memory.store.fake import FakeVectorStore
from packages.memory.ttl import compute_expires_at, filter_expired_items
from packages.memory.user_memory.export import (
    export_memories_json,
    export_memories_markdown,
)
from packages.memory.user_memory.forget import forget_memory_item
from packages.memory.user_memory.injection_guard import guard_retrieved_memories
from packages.memory.user_memory.policy import check_memory_policy


class MemoryService:
    """High-level facade for saving, searching, forgetting, and exporting memory."""

    def __init__(
        self,
        *,
        embedder: EmbeddingProvider | None = None,
        store: VectorStore | None = None,
        bm25: BM25Index | None = None,
        metrics: MemoryMetrics | None = None,
    ) -> None:
        self._embedder: EmbeddingProvider = embedder or FakeEmbeddingProvider()
        self._store: VectorStore = store or FakeVectorStore()
        self._bm25 = bm25 or BM25Index()
        self._metrics = metrics or MemoryMetrics()
        self._items: dict[str, tuple[str, MemoryItem]] = {}
        self._pipeline = IngestionPipeline(
            embedder=self._embedder, store=self._store, metrics=self._metrics
        )
        self._retriever = HybridRetriever(
            embedder=self._embedder,
            store=self._store,
            bm25=self._bm25,
            reranker=LexicalOverlapReranker(),
            metrics=self._metrics,
        )

    async def save_memory(
        self,
        ctx: ScopeContext,
        *,
        text: str,
        scope: MemoryScope = MemoryScope.user,
        kind: MemoryKind = MemoryKind.fact,
        source: str = "tool",
        sensitivity: MemorySensitivity = MemorySensitivity.internal,
        ttl_days: int | None = None,
        is_org_admin: bool = False,
    ) -> MemoryItem:
        """Validate policy & ACL, then persist and index a MemoryItem."""
        owner_id = ctx.owner_id_for(scope)
        check_memory_access(
            ctx,
            scope=scope,
            owner_id=owner_id,
            action=MemoryAction.write,
            is_org_admin=is_org_admin,
        )
        check_memory_policy(text)

        now = utc_now()
        item = MemoryItem(
            id=new_ulid(),
            scope=scope,
            kind=kind,
            text=text.strip(),
            source=source,
            sensitivity=sensitivity,
            created_at=now,
            expires_at=compute_expires_at(scope, ttl_days=ttl_days, now=now),
        )
        self._items[item.id] = (owner_id, item)
        vec = (await self._embedder.embed([item.text]))[0]
        await self._store.upsert(
            [
                VectorRecord(
                    id=item.id,
                    owner_id=owner_id,
                    scope=scope,
                    source_id=item.id,
                    text=item.text,
                    embedding=vec,
                    metadata={
                        "title": f"{kind.value}:{item.id[:8]}",
                        "kind": kind.value,
                    },
                )
            ]
        )
        self._bm25.add(
            [
                BM25Document(
                    id=item.id,
                    owner_id=owner_id,
                    scope=scope,
                    source_id=item.id,
                    text=item.text,
                    metadata={
                        "title": f"{kind.value}:{item.id[:8]}",
                        "kind": kind.value,
                    },
                )
            ]
        )
        return item

    async def search_memory(
        self,
        ctx: ScopeContext,
        *,
        query: MemoryQuery,
    ) -> list[RetrievedChunk]:
        """Hybrid-search visible scopes and filter out poisoned memories."""
        targets = (
            [(query.scope, ctx.owner_id_for(query.scope))]
            if query.scope is not None
            else ctx.visible_owners()
        )
        raw_hits: list[RetrievedChunk] = []
        for target_scope, owner_id in targets:
            check_memory_access(
                ctx, scope=target_scope, owner_id=owner_id, action=MemoryAction.read
            )
            hits = await self._retriever.retrieve(
                owner_id=owner_id, query=query, scope=target_scope
            )
            raw_hits.extend(hits)
        raw_hits.sort(key=lambda h: h.score, reverse=True)
        guarded = guard_retrieved_memories(raw_hits[: query.k])
        return guarded.safe_chunks

    async def ingest_document(
        self,
        ctx: ScopeContext,
        *,
        document_id: str,
        scope: MemoryScope,
        title: str,
        data: bytes,
        mime_type: str = "text/plain",
        filename: str = "",
        is_org_admin: bool = False,
    ) -> IngestionResult:
        """Ingest a knowledge document under strict ownership and ACL checks."""
        owner_id = ctx.owner_id_for(scope)
        check_memory_access(
            ctx,
            scope=scope,
            owner_id=owner_id,
            action=MemoryAction.write,
            is_org_admin=is_org_admin,
        )
        return await self._pipeline.ingest_bytes(
            document_id=document_id,
            owner_id=owner_id,
            scope=scope,
            title=title,
            data=data,
            mime_type=mime_type,
            filename=filename,
        )

    async def forget_memory(
        self,
        ctx: ScopeContext,
        *,
        item_id: str,
        scope: MemoryScope = MemoryScope.user,
        is_org_admin: bool = False,
    ) -> int:
        """Hard-delete item_id and all associated chunks/vectors."""
        owner_id = ctx.owner_id_for(scope)
        check_memory_access(
            ctx,
            scope=scope,
            owner_id=owner_id,
            action=MemoryAction.delete,
            is_org_admin=is_org_admin,
        )
        stored = self._items.get(item_id)
        if stored is not None and stored[0] == owner_id:
            del self._items[item_id]
        return await forget_memory_item(
            owner_id=owner_id, item_id=item_id, store=self._store, bm25=self._bm25
        )

    def export_user_memory(self, ctx: ScopeContext, *, fmt: str = "json") -> str:
        """Export active user-scoped memories as JSON or Markdown."""
        owner_id = ctx.owner_id_for(MemoryScope.user)
        check_memory_access(
            ctx, scope=MemoryScope.user, owner_id=owner_id, action=MemoryAction.read
        )
        items = filter_expired_items(
            [
                item
                for oid, item in self._items.values()
                if oid == owner_id and item.scope == MemoryScope.user
            ]
        )
        if fmt == "markdown":
            return export_memories_markdown(items)
        return export_memories_json(items)


__all__ = ["MemoryService"]
