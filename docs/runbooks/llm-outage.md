# Runbook: LLM & Search Provider Outage (429 / 5xx / SearXNG Drop)

**Scope**: Primary LLM provider outages or throttling (`Anthropic`, `Gemini`, `OpenAI-compat`) and self-hosted **SearXNG** search outages or `format=json` failures.

---

## 1. Symptoms & Alert Triggers

- Alerts from `infra/alerts/rules.yml`: `LLMProviderOutage` (`llm_errors_total / llm_requests_total > 50%` or `llm_circuit_breaker_open == 1`), or elevated `LLM_RATE_LIMITED` (`429`) / `LLM_OVERLOADED` (`503`) error rates.
- Circuit breakers opening in `packages/llm/circuit_breaker.py`.
- `GET /readyz` reports degraded search readiness or `web_search` falls back unexpectedly / returns errors.
- Users report slow task execution, repeated retries, or `LLM_OVERLOADED` / `RATE_LIMITED` task failures.

---

## 2. Quick Triage

### A. Check Platform Readiness & Provider Errors

```bash
curl -fsS "${API_BASE_URL:-http://localhost:8000}/readyz" | jq .
```

Inspect structured logs (`packages/observability/logging.py`) for:
- `LLM_RATE_LIMITED` (`429`), `LLM_OVERLOADED` (`503`), `Timeout`, or `AuthError` (`401/403` — invalid/revoked key).
- Circuit breaker state transitions (`closed -> open -> half-open`).

### B. Check Self-Hosted SearXNG JSON Endpoint (Admin-Only)

Test `SEARXNG_URL` directly from the admin/backend host (never expose `SEARXNG_URL` to users or sandboxes):

```bash
curl -i --max-time 5 "${SEARXNG_URL}/search?q=ping&format=json" | head -n 30
```

Expected: `HTTP/1.1 200 OK` with `Content-Type: application/json`.
- **`403 Forbidden` or `text/html` response**: `format=json` is disabled or rate-limited in SearXNG config. Check `infra/searxng/settings.yml` (`search.formats: [html, json]`, `server.limiter: false`, `server.public_instance: false`).
- **Connection refused / timeout**: SearXNG container (`docker compose ps searxng`), Lightning AI `:8099` supervisor process (`infra/lightning/start.sh`), or HTTPS tunnel dropped.

---

## 3. Automatic Resilience vs. Manual Mitigation

### Part 1: LLM Provider Outage

The platform handles transient faults via `packages/llm/rate_limiter.py` → `retry.py` (exponential backoff + `Retry-After`) → `circuit_breaker.py` → `fallback_chain.py` (`primary -> secondary -> tertiary`).

Note: `BadRequest` (`400`) and `ContextTooLong` (`422`) **do not** trigger fallback (the latter triggers `packages/context/compactor.py`).

#### Manual Provider Failover

If the primary provider (`anthropic`) suffers prolonged outage or exhausted account quota, manually promote a healthy secondary provider from `packages/config/model_catalog.yaml`:

**Fail over to Gemini:**

```dotenv
LLM_PRIMARY_PROVIDER=gemini
LLM_DEFAULT_PLANNER_MODEL=gemini-2.5-pro
LLM_DEFAULT_EXECUTOR_MODEL=gemini-2.5-flash
LLM_DEFAULT_SUMMARIZER_MODEL=gemini-2.5-flash
```

**Fail over to OpenAI-compatible:**

```dotenv
LLM_PRIMARY_PROVIDER=openai-compat
LLM_DEFAULT_PLANNER_MODEL=gpt-4o
LLM_DEFAULT_EXECUTOR_MODEL=gpt-4o-mini
LLM_DEFAULT_SUMMARIZER_MODEL=gpt-4o-mini
```

Apply the environment update and roll restart `api` and `worker`:

```bash
docker compose -f infra/docker-compose.yml up -d --no-deps api worker
```

(On Render or Lightning AI Studio, update service env vars and trigger restart / re-run `infra/lightning/start.sh`.)

### Part 2: Self-Hosted SearXNG Outage

`packages/tools/web_search/tool.py` uses the priority chain:
`searxng` (`searxng.py`) → `brave` (`brave.py`) → `tavily` (`tavily.py`) → `serper` (`serper.py`) → optional built-in `DuckDuckGo` (`ENABLE_DDG_FALLBACK=true`).

1. **If SearXNG container/process is down**:
   - Docker Compose: `docker compose -f infra/docker-compose.yml restart searxng`
   - Lightning AI Studio: check internal SearXNG bound to `127.0.0.1:8099` in `infra/lightning/start.sh` logs and restart it.
2. **If `format=json` is rejected (`403` / HTML)**:
   - Verify `infra/searxng/settings.yml` is mounted at `/etc/searxng/settings.yml` with:
     ```yaml
     search:
       formats:
         - html
         - json
     server:
       limiter: false
       public_instance: false
     ```
3. **Temporary Bypass During Prolonged SearXNG Outage**:
   - Ensure at least one fallback key (`BRAVE_SEARCH_API_KEY`, `TAVILY_API_KEY`, or `SERPER_API_KEY`) or `ENABLE_DDG_FALLBACK=true` is configured so `web_search` stays operational without user interruption.

---

## 4. User Communication

When degraded latency or temporary failures impact active users, publish a status banner/update in both Thai (`th` default) and English (`en`):

- **Never disclose** internal provider names/keys, internal IPs, or the admin-only `SEARXNG_URL`.
- **Thai (`th`)**:
  > ขณะนี้ผู้ให้บริการประมวลผล AI ภายนอกมีอัตราการใช้งานสูงกว่าปกติ ระบบกำลังสลับไปยังเส้นทางสำรองอัตโนมัติ งานบางรายการอาจใช้เวลานานขึ้นชั่วคราว หากงานล้มเหลวสามารถกดส่งใหม่อีกครั้งได้ทันที
- **English (`en`)**:
  > An upstream AI/search provider is experiencing elevated latency or throttling. Automatic fallback routing is active; tasks may run slightly slower than usual. Any failed tasks marked retryable can be re-submitted safely.

---

## 5. Verification

1. `curl -fsS "${SEARXNG_URL}/search?q=ping&format=json"` returns HTTP `200` JSON (if SearXNG is in use).
2. `curl -fsS "${API_BASE_URL}/readyz"` reports `status: "ready"` and `search.fallback_available: true`.
3. Run a smoke task or `.venv/bin/python -m evals.runner --mode live` (or target `T03_news_ai.yaml` in staging; check `--help` for task filter flags) to confirm tool + LLM completion.
