# Guide: Adding an LLM Provider

The LLM subsystem (`packages/llm/`) provides a unified async interface (`LLMClient`) with role-based model routing, cross-provider fallback, token-bucket rate limiting, circuit breaking, prompt caching, and exact `Decimal` cost accounting.

---

## 1. Architecture & Layer Constraints

- **Allowed Dependencies**: `packages/llm` may import `contracts`, `config`, `security`, and `observability`.
- **Forbidden Dependencies (`.importlinter`)**: `packages/llm` **must never** import `packages/db`, `agent_core`, or `apps/*`. Usage persistence uses `UsageSink` (`packages/contracts/tool.py`) injected at runtime.
- **Zero Sandbox Exposure**: Real provider API keys live exclusively on the API/Worker server (`packages/config/settings.py` / `secrets.py`). Sandbox access—if ever needed—uses short-lived proxy tokens from `packages/llm/proxy_auth.py`.

---

## 2. Step-by-Step Guide

### Step 1: Add Settings & Secrets

1. **`packages/config/secrets.py`**: Add the provider secret field (e.g., `myprovider_api_key: OptionalSecret = None`) to `SecretsConfig` so it is automatically included in `non_empty_values()` for `secret_scrubber` log/output masking.
2. **`packages/config/settings.py`**: Add fields to `LLMSettings`, update `LLMProviderName` (`Literal["anthropic", "gemini", "openai-compat", ...]`), update `_build_flat_env_map()`, and include production startup validation in `Settings._validate_environment_invariants()`.
3. **`.env.example`**: Document the new env variable with an empty placeholder.

### Step 2: Register Models in `packages/config/model_catalog.yaml`

Add each supported model with `Decimal`-formatted string prices (never raw floats) and role tags (`planner`, `executor`, `summarizer`, `judge`):

```yaml
  - id: my-model-pro
    provider: myprovider
    context_window: 200000
    max_output_tokens: 16384
    price_in_per_mtok: "2.00"
    price_out_per_mtok: "8.00"
    price_cache_read_per_mtok: "0.20"
    price_cache_write_per_mtok: "2.50"
    supports_tools: true
    supports_vision: true
    role_tags:
      - planner
      - executor
```

Verify `packages/config/model_catalog.py` (`ModelProvider` enum) recognizes the provider identifier.

### Step 3: Implement `LLMProvider` (`packages/llm/providers/<name>.py`)

Implement the `LLMProvider` protocol defined in `packages/llm/base.py`:

```python
async def chat(self, request: LLMRequest) -> LLMResponse: ...
async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]: ...
async def count_tokens(self, request: LLMRequest) -> int: ...
```

Key implementation requirements:
1. **Message Conversion (`packages/llm/message_builder.py`)**:
   - Translate `LLMMessage` (`TextBlock`, `ToolUseBlock`, `ToolResultBlock`, `ImageBlock`) into the vendor payload.
   - Preserve `validate_tool_pairs` invariants (`packages/contracts/llm.py`): every `tool_result` must remain paired to its `tool_use.id`.
2. **Tool Schema Conversion (`packages/llm/tool_schema_converter.py`)**:
   - Strip or transform unsupported JSON Schema keywords (e.g., `$defs`, `anyOf`, `additionalProperties`) according to the vendor API rules.
3. **Prompt Caching (`packages/llm/prompt_cache.py`)**:
   - Honor `LLMRequest.cache_breakpoints` so the static `system` → `tools` → `notes/plan` prefix stays cacheable.
4. **Response Parsing & Streaming (`packages/llm/response_parser.py`, `streaming.py`)**:
   - Map vendor finish codes to normalized `StopReason` (`end_turn`, `tool_use`, `max_tokens`, `stop_sequence`, `error`).
   - Populate `Usage(tokens_in, tokens_out, cache_read_tokens, cache_write_tokens)`.
5. **Error Mapping (`packages/llm/errors.py`)**:
   - Translate vendor exceptions/HTTP statuses into canonical `LLMError` subclasses:
     - `429` → `RateLimited(retry_after=...)` (triggers retry + fallback chain)
     - `500/502/503/529` → `Overloaded` (triggers retry + circuit breaker + fallback)
     - Context limit exceeded → `ContextTooLong` (triggers compaction in `agent_core`, **not** fallback)
     - `401/403` → `AuthError`
     - `400` → `BadRequest` (never retried or failed over)
     - Timeout → `Timeout`

### Step 4: Wire into Registry & Routing

1. **`packages/llm/registry.py`**: Register the provider factory by name and instantiate from `Settings`.
2. **`packages/llm/routing_policy.py` & `fallback_chain.py`**: Define where the new provider sits in role routing and fallback order (`primary → secondary → tertiary`).

> [!TIP]
> If the provider exposes an OpenAI-compatible Chat Completions endpoint, you often do not need a new provider module—configure `LLM_PRIMARY_PROVIDER=openai-compat`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, and add the model entries to `packages/config/model_catalog.yaml`.

### Step 5: Write Unit Tests

Create `tests/unit/llm/providers/test_<name>.py` (registered in `docs/plan/manifest.json`):
- Mock all HTTP/SDK calls with `respx` or fake transports—never hit live vendor endpoints in unit tests.
- Cover text completion, multi-tool calls, streaming delta accumulation, cache breakpoint attachment, `Usage` extraction, and HTTP 429/503/400 error mapping.
- Update `tests/unit/config/test_model_catalog.py` if adding a new `ModelProvider` enum member.

---

## 3. Verification

```bash
.venv/bin/ruff check packages/config packages/llm tests/unit/llm
.venv/bin/mypy --strict --namespace-packages --explicit-package-bases packages/config packages/llm
.venv/bin/lint-imports
.venv/bin/pytest tests/unit/config tests/unit/llm -v
```

To benchmark latency and per-task USD cost once live keys are configured:

```bash
.venv/bin/python scripts/benchmark_llm.py
```
