# Runbook: Zero-Downtime pgvector Memory & Knowledge Reindex

**Scope**: Reindexing `memory_items` / `knowledge_chunks` in PostgreSQL (`pgvector`) when changing `EmbeddingProvider`, `model_id`, vector dimensions, or HNSW/IVFFlat index parameters (`R-EXT-18`).

---

## 1. Preconditions & Safety Rules

- **Never** mix embeddings from two different models/dimensions in the same active column or index.
- Keep existing reads serving from the active index generation while backfilling the new generation in the background.
- Verify `pgvector` degradation circuit breaker (`packages/agent_core/memory_flow.py`) is healthy so agent tasks continue running even if `pgvector` latency spikes.

---

## 2. Zero-Downtime Reindex Procedure

### Step 1: Provision Target Index / Shadow Column
1. Add the new embedding column or versioned `embedding_model` partition (`index_generation = v2`) via Alembic migration.
2. Create the HNSW index `CONCURRENTLY` (or after bulk backfill for faster build):
   ```sql
   CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_knowledge_chunks_vec_v2
   ON knowledge_chunks USING hnsw (embedding_v2 vector_cosine_ops)
   WHERE index_generation = 2;
   ```

### Step 2: Run Background Backfill Worker
1. Start the ingestion/reindex job in batches (rate-limited to protect embedding provider quotas and Postgres IOPS):
   ```bash
   .venv/bin/python -m packages.memory.reindex \
     --target-generation 2 \
     --batch-size 64 \
     --max-concurrency 4
   ```
2. Monitor progress until `COUNT(*) WHERE embedding_v2 IS NULL` reaches `0`.

### Step 3: Atomic Cutover & Verification
1. Switch `MEMORY_ACTIVE_GENERATION=2` and target `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` in runtime config.
2. Smoke-test `POST /v1/knowledge/search` with a known Thai/English query and verify citations return accurately.
3. Keep `v1` column for 24h rollback window before dropping it in a follow-up migration.
