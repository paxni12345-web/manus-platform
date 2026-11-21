"""PostgreSQL pgvector HNSW VectorStore with mandatory owner/scope filtering.

Callers: MemoryService, ingestion pipeline, and hybrid retriever.
Constraints: Uses parameterized SQL; never returns cross-owner rows.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any, Protocol

from sqlalchemy import text

from packages.contracts.common import JsonDict
from packages.contracts.memory import MemoryScope
from packages.memory.store.base import VectorRecord, VectorSearchHit


class AsyncSqlExecutor(Protocol):
    """Minimal async SQLAlchemy-compatible session/connection protocol."""

    async def execute(self, statement: Any, params: Any = None) -> Any: ...


class PgVectorStore:
    """pgvector-backed VectorStore operating on memory_chunks."""

    def __init__(self, session: AsyncSqlExecutor) -> None:
        self._session = session

    async def upsert(self, records: Sequence[VectorRecord]) -> int:
        if not records:
            return 0
        stmt = text(
            "UPDATE memory_chunks SET embedding = CAST(:emb AS JSONB) "
            "WHERE id = :id AND owner_id = :owner_id"
        )
        for rec in records:
            await self._session.execute(
                stmt,
                {
                    "id": rec.id,
                    "owner_id": rec.owner_id,
                    "emb": json.dumps(rec.embedding),
                },
            )
        return len(records)

    async def search(
        self,
        *,
        owner_id: str,
        scope: MemoryScope | None,
        query_embedding: Sequence[float],
        k: int = 5,
        filters: JsonDict | None = None,
    ) -> list[VectorSearchHit]:
        del filters
        vec_literal = "[" + ",".join(f"{x:.8f}" for x in query_embedding) + "]"
        if scope is not None:
            stmt = text(
                "SELECT mc.id, mc.owner_id, COALESCE(mi.scope, 'user') AS scope, "
                "COALESCE(mc.item_id, mc.document_id, mc.id) AS source_id, mc.text, "
                "1.0 - (mc.embedding::vector <=> CAST(:qvec AS vector)) AS score "
                "FROM memory_chunks mc "
                "LEFT JOIN memory_items mi ON mc.item_id = mi.id "
                "WHERE mc.owner_id = :owner_id AND mc.embedding IS NOT NULL "
                "AND mi.scope = :scope "
                "ORDER BY mc.embedding::vector <=> CAST(:qvec AS vector) "
                "LIMIT :lim"
            )
        else:
            stmt = text(
                "SELECT mc.id, mc.owner_id, COALESCE(mi.scope, 'user') AS scope, "
                "COALESCE(mc.item_id, mc.document_id, mc.id) AS source_id, mc.text, "
                "1.0 - (mc.embedding::vector <=> CAST(:qvec AS vector)) AS score "
                "FROM memory_chunks mc "
                "LEFT JOIN memory_items mi ON mc.item_id = mi.id "
                "WHERE mc.owner_id = :owner_id AND mc.embedding IS NOT NULL "
                "ORDER BY mc.embedding::vector <=> CAST(:qvec AS vector) "
                "LIMIT :lim"
            )
        params: dict[str, Any] = {
            "owner_id": owner_id,
            "qvec": vec_literal,
            "lim": max(1, min(k, 20)),
        }
        if scope is not None:
            params["scope"] = scope.value
        res = await self._session.execute(stmt, params)
        rows = res.fetchall()
        hits: list[VectorSearchHit] = []
        for row in rows:
            rec = VectorRecord(
                id=str(row[0]),
                owner_id=str(row[1]),
                scope=MemoryScope(str(row[2])),
                source_id=str(row[3]),
                text=str(row[4]),
                embedding=list(query_embedding),
            )
            hits.append(VectorSearchHit(record=rec, score=max(0.0, float(row[5]))))
        return hits

    async def delete_by_source(self, *, owner_id: str, source_id: str) -> int:
        stmt = text(
            "DELETE FROM memory_chunks "
            "WHERE owner_id = :owner_id "
            "AND (item_id = :sid OR document_id = :sid)"
        )
        res = await self._session.execute(
            stmt, {"owner_id": owner_id, "sid": source_id}
        )
        return int(getattr(res, "rowcount", 0) or 0)

    async def delete_by_owner(self, *, owner_id: str) -> int:
        stmt = text("DELETE FROM memory_chunks WHERE owner_id = :owner_id")
        res = await self._session.execute(stmt, {"owner_id": owner_id})
        return int(getattr(res, "rowcount", 0) or 0)


__all__ = ["AsyncSqlExecutor", "PgVectorStore"]
