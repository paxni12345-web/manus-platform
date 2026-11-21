# Guide: Adding an Embedding Provider

The memory and knowledge subsystem (`packages/memory/`) supports pluggable embedding providers behind a unified async interface so `pgvector` indexing and retrieval remain vendor-neutral.

---

## 1. Provider Interface (`packages/memory/embeddings/base.py`)

Every provider implements `EmbeddingProvider`:

```python
from typing import Protocol


class EmbeddingProvider(Protocol):
    @property
    def model_id(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, query: str) -> list[float]: ...
```

### Invariants
- `dimensions` must match the target `pgvector` column/index dimension (default `1536`, or configured per index generation during reindexing).
- `embed_texts` must batch large inputs safely and respect provider token/payload limits.
- Transient `429`/`5xx` errors must use bounded retries with backoff; never block the main agent loop indefinitely (`R-EXT-18`).
- Provider API keys come strictly from `packages/config/settings.py` / `SecretsConfig` and must never appear in logs or tool outputs.

---

## 2. Step-by-Step Implementation

1. **Create the provider module** under `packages/memory/embeddings/<provider>.py` (e.g. `voyage.py` or `ollama.py`):
   - Implement `model_id`, `dimensions`, `embed_texts`, and `embed_query`.
   - Normalize or validate returned vector lengths (`len(vec) == self.dimensions`).
2. **Register in the factory** (`packages/memory/embeddings/factory.py`):
   - Map `EMBEDDING_PROVIDER=<name>` in `packages/config/settings.py` to your provider class.
3. **Update configuration & docs**:
   - Add optional env vars to `.env.example` (e.g. `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`).
4. **Write unit tests** under `tests/unit/memory/embeddings/test_<provider>.py`:
   - Mock HTTP transport (`respx` or `httpx.MockTransport`), verify batching, dimension validation, and error handling.

---

## 3. Changing Models in Production

Changing `model_id` or `dimensions` on an existing deployment requires a zero-downtime reindex so old and new vectors are never mixed in cosine similarity queries. Follow `docs/runbooks/memory-reindex.md`.
