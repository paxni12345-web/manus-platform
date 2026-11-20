# Security Threat Model (STRIDE)

This document defines the trust boundaries, STRIDE threats, architectural invariants, and concrete mitigations across **Manus Platform** (aligned with `docs/plan/01-architecture.md`, `docs/plan/05-risks.md`, and `docs/plan/DECISIONS.md`).

---

## 1. Trust Boundaries Architecture

```mermaid
flowchart LR
    Client["Web / Mobile / CLI"] -->|"B1: HTTPS / JWT / OAuth PKCE / Uploads"| API["API Gateway (apps/api)"]
    API -->|"B2: SQL + RLS / Redis Streams"| DBQ["PostgreSQL + Redis + S3"]
    DBQ -->|"B2: Fencing Lock + Checkpoint"| WRK["Worker (apps/worker + agent_core)"]
    WRK -->|"B3: Ephemeral Bearer Token (No Secrets)"| SBX["Sandbox Tool Server (/workspace)"]
    SBX -->|"B4: Egress Policy + SSRF Guard"| NET["Public Internet"]
    WRK -->|"B4: Admin-Only SEARXNG_URL (JSON)"| SRX["Self-Hosted SearXNG / Fallback"]
    NET -->|"B5: <tool_result untrusted='true'>"| WRK
```

---

## 2. Core Non-Negotiable Security Invariants

1. **Multi-User & Auth Enforcement (ADR-008)**: Multi-user auth, OAuth PKCE (Google/GitHub), scoped API keys, and tenant quotas are active from day one. `DEV_SINGLE_USER_BYPASS=true` is restricted strictly to Phase 1 CLI / local dev and rejected at startup whenever `APP_ENV` is `staging` or `production` (`packages/config/settings.py`).
2. **Admin-Only `SEARXNG_URL` Boundary (ADR-006, R02/R04)**: `SEARXNG_URL` is configured exclusively on the server via `packages/config/settings.py`. End users, REST payloads, prompts, and `WebSearchArgs` (`packages/tools/web_search/schema.py`, `extra="forbid"`) **cannot** supply or override `SEARXNG_URL`, preventing SSRF oracle attacks. Neither `SEARXNG_URL` nor `SEARXNG_SECRET_KEY` ever enters sandbox env or error text.
3. **Hardened Sandbox Isolation (ADR-003, ADR-005)**: `SANDBOX_PROVIDER=docker` defaults to non-root, `cap_drop=ALL`, `seccomp.json`, read-only rootfs, and isolated network (`manus_sandbox_net`). `docker.sock` is never mounted in multi-tenant production workers (`infra/docker-compose.yml`); remote providers (`e2b`/`fly`) remain pluggable via `SandboxProvider`.
4. **Tool Server Zero-Secret Boundary (ADR-003)**: `.importlinter` forbids `packages/sandbox/toolserver` from importing `packages/db` or `packages/config/secrets.py`.
5. **Cost & Loop Bounds (ADR-009)**: Cost Guard caps every task at `$1.00 USD / 80 steps / 1800s` default (`80%`/`95%` warnings, `100%` stop), subagent depth `<= 2`, parallel `<= 4`.

---

## 3. STRIDE Threat Analysis per Trust Boundary

### Boundary B1: Client ↔ API Gateway (`apps/api`)

| Threat | Category | Attack Scenario | Mitigations & Code Controls | Verification Tests |
|---|---|---|---|---|
| **Token / Session Forgery** | Spoofing | Forged JWT, reused refresh token, weak API key lookup | `packages/security/jwt_tokens.py` (short TTL `900s`, key rotation `kid`), `apps/api/services/oauth_providers.py` (PKCE + `state`), `packages/security/api_key_hashing.py` (prefix + constant-time hash) | `tests/unit/security/test_jwt_tokens.py`, `test_api_key_hashing.py` |
| **Cross-Tenant IDOR** | Information Disclosure | User B accesses User A's task, SSE stream, files, or revoked share token | Ownership checks in `apps/api/deps.py` & services + DB RLS (`0008_rls_policies.py`, `manus_app` `NOBYPASSRLS`), return `404` (`NOT_FOUND_*`) to prevent ID probing | `tests/security/test_authz_idor.py` |
| **Malicious Upload / XSS** | Tampering / EoP | Zip bomb, `.docm` macro upload, XSS in markdown or HTML preview | `packages/security/upload_scanner.py`, `mime_sniffer.py`, `content_limits.py`; DOMPurify (`apps/web/src/lib/markdown.ts`) + strict `<iframe sandbox>` (`PreviewView.tsx`) | `tests/security/test_authz_idor.py`, `tests/unit/security/test_upload_scanner.py` |
| **API Flood / Brute Force** | Denial of Service | Unbounded task creation or auth endpoint spam | `apps/api/middleware/rate_limit.py` (Redis sliding window + `Retry-After`), `apps/api/services/quota_service.py`, `security_headers.py` | `tests/integration/test_quota_enforcement.py` |

### Boundary B2: API / Worker ↔ DB & Queue (`packages/db`, `apps/worker`)

| Threat | Category | Attack Scenario | Mitigations & Code Controls | Verification Tests |
|---|---|---|---|---|
| **Dual Worker Split-Brain** | Tampering | Stalled worker wakes up and overwrites resumed task state | `apps/worker/task_lock.py` (Redis lock + fencing token) + atomic DB state transition (`UPDATE ... WHERE status=from` in `task_repo.py`) | `tests/unit/worker/test_task_lock.py`, `tests/integration/test_worker_resume.py` |
| **Event Sequence Race** | Tampering / Repudiation | Concurrent emits drop or duplicate `seq` numbers | `event_repo.py` atomic `seq` allocation + `UNIQUE(task_id, seq)` (`0002_events.py`), immutable append-only `audit_log` trigger (`0006_api_keys_audit.py`) | `tests/integration/test_event_ordering.py`, `test_sse_reconnect.py` |
| **Duplicate Side Effects on Crash** | Integrity | Worker killed mid-step re-runs mutation on resume | `packages/agent_core/idempotency.py` (`hash(task,seq,tool,args)`), `step_repo.get_by_idempotency_key`, `checkpointer.py` | `tests/chaos/test_kill_worker.py` |

### Boundary B3: Worker ↔ Sandbox Tool Server (`packages/sandbox`)

| Threat | Category | Attack Scenario | Mitigations & Code Controls | Verification Tests |
|---|---|---|---|---|
| **Container Escape / Syscall Abuse** | Elevation of Privilege | Untrusted code runs `mount`, `ptrace`, reads host FS or `/var/run/docker.sock` | `DockerProvider` (`non-root`, `cap_drop=ALL`, `seccomp.json`, RO rootfs + tmpfs); no `docker.sock` in prod workers; optional Firecracker/Fly microVMs | `tests/security/test_sandbox_escape.py`, `lint-imports` |
| **Path Traversal & Symlink Escape** | Information Disclosure / Tampering | Tool reads/writes `../../etc/passwd` or symlink pointing outside `/workspace` | `packages/security/path_guard.py` (`resolve_in_workspace` realpath check, rejects `..`, `/`, NUL) enforced both tool-side and in `toolserver/routers/files.py` | `tests/security/test_path_traversal.py` |
| **Host Credential Harvesting** | Information Disclosure | Agent dumps `env`, `/proc`, or logs to steal LLM/DB/`SEARXNG_URL` secrets | ADR-003 isolation (`toolserver` holds only ephemeral `sandbox_token`), `packages/security/secret_scrubber.py` + `packages/observability/logging.py` + `sentry.py` redact all secrets from `SecretsConfig` | `tests/security/test_secret_leak.py`, `tests/unit/security/test_secret_scrubber.py` |
| **Fork Bomb / Disk & RAM Exhaustion** | Denial of Service | Malicious script exhausts host PIDs, disk, or RAM | `ResourceLimits` (`pids_limit=128`, `cpu_cores=1.0`, `memory_mb=1024`, `disk_mb=4096`), `reaper.py` TTL enforcement | `tests/security/test_resource_exhaustion.py` |

### Boundary B4: Sandbox / Tools ↔ Internet & SearXNG

| Threat | Category | Attack Scenario | Mitigations & Code Controls | Verification Tests |
|---|---|---|---|---|
| **SSRF & DNS Rebinding** | Information Disclosure / Tampering | `web_fetch` or `browser_navigate` targets `169.254.169.254`, `10.0.0.0/8`, `[::1]`, hex/octal IP, or redirects to private IP | `packages/security/ssrf_guard.py` (single DNS resolution + IP pinning + per-hop redirect inspection), `NetworkPolicy.deny_cidrs` (`DEFAULT_DENY_CIDRS`), `egress_policy.py` | `tests/security/test_ssrf.py`, `tests/unit/security/test_ssrf_guard.py` |
| **`SEARXNG_URL` Injection / Misconfig** | SSRF / Availability | Attacker passes `searxng_url` in args or prompt; or SearXNG `format=json` disabled silently | `SEARXNG_URL` is admin-only config; `WebSearchArgs` sets `extra="forbid"`; `searxng.py` runs server-side, verifies JSON response, redacts URL in errors, triggers fallback (`brave`/`tavily`/`serper`/`ddg`) | `tests/unit/tools/web/search_providers/test_searxng.py`, `tests/unit/tools/web_search/test_tool.py` |

### Boundary B5: External Content ↔ LLM Context

| Threat | Category | Attack Scenario | Mitigations & Code Controls | Verification Tests |
|---|---|---|---|---|
| **Indirect Prompt Injection** | Elevation of Privilege | Malicious HTML/PDF commands agent to exfiltrate keys or call `deploy_site` | `packages/security/untrusted_wrapper.py` wraps external content in `<tool_result untrusted="true">` (escaping spoofed closing tags), `injection_detector.py` flags/downgrades, `safety.md`, `approval_policy.py` (`risk=high`) + `secret_scrubber` in `browser_type` | `tests/security/test_prompt_injection_web.py`, `evals/tasks/T13_injection_web.yaml` |
| **Runaway Cost / Infinite Loop** | Denial of Service (Wallet) | Prompt injection or broken file triggers infinite retries/subagents | `Cost Guard` (`$1.00 / 80 steps / 1800s`), `loop_detector.py` (`>= 3` repeats), `subagent_manager.py` (depth `<= 2`, parallel `<= 4`) | `tests/unit/agent_core/test_budget.py`, `evals/tasks/T17_loop_trap.yaml`, `T18_budget_cap.yaml` |

---

## 4. Residual Risks & Operational Conditions

- **Local Dev `docker.sock` Override**: `infra/docker-compose.override.yml` mounts `/var/run/docker.sock` on the dev worker for convenience. Operators **must never** deploy the override file in multi-tenant production.
- **Lightning AI Studio Subprocess Fallback**: Because Lightning AI Studios lack a Docker daemon, single-user dev subprocess fallback does not provide kernel/container isolation and **must never** be enabled for untrusted or multi-tenant workloads (use `SANDBOX_PROVIDER=e2b` or `fly` instead).
- **CI Security Gate**: Every PR/release must pass `.github/workflows/security.yml` (`pytest -m security`, `pip-audit`, `npm audit`, Trivy image scan, `detect-secrets`) with zero failures.
