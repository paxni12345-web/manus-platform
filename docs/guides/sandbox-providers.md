# Guide: Sandbox Providers (Docker, E2B, Fly & Non-Docker Fallbacks)

Every tool that runs code, executes shell commands, manipulates `/workspace`, or launches headless Chromium runs inside an isolated Linux **Sandbox** managed by `SandboxManager` (`packages/sandbox/manager.py`) behind the pluggable `SandboxProvider` protocol (`packages/sandbox/providers/base.py`).

---

## 1. Provider Comparison

| Feature | `docker` (Default) | `e2b` (Optional Remote) | `fly` (Optional Remote) | `fake` (Tests Only) |
|---|---|---|---|---|
| **Implementation** | `packages/sandbox/providers/docker.py` | `packages/sandbox/providers/e2b.py` | `packages/sandbox/providers/fly.py` | `packages/sandbox/providers/fake.py` |
| **Isolation** | Hardened container (`non-root`, `cap_drop=ALL`, `seccomp.json`, RO rootfs) | Cloud Firecracker MicroVM | Fly Machines MicroVM | In-memory mock FS & exec |
| **Target Environments** | Local dev, single-host VPS, Docker Compose (`SANDBOX_PROVIDER=docker`) | Render, Lightning AI Studio, multi-tenant cloud | Render, Lightning AI Studio, multi-tenant cloud | `pytest -m unit` |
| **Host `docker.sock` Needed?** | Yes in local dev (`infra/docker-compose.override.yml`); use TLS `DOCKER_HOST` or remote provider in prod | No | No | No |
| **Warm Pool & TTL** | `pool.py` (2–5 containers), idle 15m / hard 4h | Managed via `SandboxManager` + `reaper.py` | Managed via `SandboxManager` + `reaper.py` | Instant |
| **Required Env Vars** | `SANDBOX_DOCKER_IMAGE`, `SANDBOX_DOCKER_NETWORK` | `E2B_API_KEY` | `FLY_API_TOKEN`, `FLY_APP_NAME` | None |

---

## 2. Pluggable `SandboxProvider` Architecture

`packages/sandbox/providers/base.py` defines the uniform lifecycle interface:

```text
create(spec) -> start(id) -> get_endpoint(id) -> exec_raw(id, req) -> stop(id) -> delete(id)
                                                                       └─ list() (for reaper)
```

`SandboxManager` (`packages/sandbox/manager.py`) enforces:
- **Lazy Acquisition**: A sandbox is provisioned only on the first sandbox-backed tool call (`shell_*`, `file_*`, `browser_*`, `python_exec`), never when a pure-text or search-only task starts.
- **Single Sandbox per Task**: Concurrent read-only tool calls share the same `sandbox_id` via locking.
- **Lifecycle & TTL (`packages/sandbox/reaper.py`)**:
  - **Idle TTL (`SANDBOX_IDLE_TTL_SECONDS=900`, 15 min)**: Snapshots `/workspace` (`tar+zstd`) to S3/MinIO via `snapshot.py` and stops the sandbox.
  - **Hard TTL (`SANDBOX_HARD_TTL_SECONDS=14400`, 4 hours)**: Permanently deletes the sandbox and reclaims orphaned provider instances.
- **Zero Secrets Inside Sandbox (ADR-003)**: `packages/sandbox/toolserver/*` never receives `DATABASE_URL`, LLM API keys, or admin-only `SEARXNG_URL`.

---

## 3. Hardened Docker Default (`SANDBOX_PROVIDER=docker`)

Docker is the primary, zero-vendor-lock-in provider for local development, Phase 1 CLI, and self-hosted deployments.

Key hardening controls applied by `DockerProvider`:
- Custom image (`packages/sandbox/image/Dockerfile`) running as non-root user.
- `cap_drop=ALL` and `no-new-privileges`.
- Allowlist syscall profile (`packages/sandbox/image/seccomp.json`) blocking `mount`, `ptrace`, `kexec_load`, `bpf`, and kernel module syscalls.
- Read-only root filesystem (`/`), with writable bounded mounts only for `/workspace` and `/tmp`.
- Strict `ResourceLimits` (`packages/contracts/sandbox.py`): `cpu_cores=1.0`, `memory_mb=1024`, `disk_mb=4096`, `pids_limit=128`, `cmd_timeout_s=120`.
- Dedicated bridge network (`SANDBOX_DOCKER_NETWORK=manus_sandbox_net`) isolated from the `backend` Compose network (`postgres`, `redis`, `minio`, `searxng`).

> [!CAUTION]
> **Never mount `/var/run/docker.sock` in a multi-tenant production worker container.** `infra/docker-compose.yml` intentionally omits `docker.sock` on the `worker` service; only `infra/docker-compose.override.yml` mounts it for local development. In production, either connect `DOCKER_HOST` to a dedicated TLS-authenticated sandbox host or switch to `e2b` / `fly`.

---

## 4. Switching Providers

Set environment variables and restart the `worker` (and `api` if using `sandbox_gateway`):

### Switch to E2B

```dotenv
SANDBOX_PROVIDER=e2b
E2B_API_KEY=e2b_...
SANDBOX_TOKEN_SECRET=<32+ char random secret>
```

### Switch to Fly Machines

```dotenv
SANDBOX_PROVIDER=fly
FLY_API_TOKEN=FlyV1 ...
FLY_APP_NAME=manus-sandboxes-prod
SANDBOX_TOKEN_SECRET=<32+ char random secret>
```

Note that `Settings._validate_environment_invariants()` (`packages/config/settings.py`) fails fast on startup in `APP_ENV=production` if `E2B_API_KEY` or `FLY_API_TOKEN` + `FLY_APP_NAME` are missing for the selected provider.

---

## 5. Cloud Deployment Topologies & Non-Docker Fallback

| Deployment Target | Config Entrypoint | Sandbox Recommendation |
|---|---|---|
| **Docker Compose (Local / VPS)** | `infra/docker-compose.yml` (+ `.override.yml` locally) | `SANDBOX_PROVIDER=docker` (build `manus-sandbox:latest` via `make sandbox-image`); on multi-tenant VPS, point `DOCKER_HOST` to an isolated remote Docker daemon or use `e2b`/`fly`. |
| **Lightning AI Studio** | `infra/lightning/start.sh` | **Non-Docker Fallback Note**: Lightning AI Studios do **not** run a Docker daemon inside the Studio environment. For multi-tenant or untrusted execution, set `SANDBOX_PROVIDER=e2b` or `fly` (or a remote TLS `DOCKER_HOST`). Only in **single-user development** (`DEV_SINGLE_USER_BYPASS=true` and `ALLOW_LOCAL_SUBPROCESS_FALLBACK=true`, explicitly blocked by `start.sh` when `APP_ENV=production`) may the local-subprocess fallback be used—never expose that mode to untrusted users. |
| **Render** | `infra/render/render.yaml` | Managed Render services lack `docker.sock`; `render.yaml` defaults to `SANDBOX_PROVIDER=e2b` (or configure `fly`) with `sync: false` secrets. |

---

## 6. Verification

```bash
# Unit tests (no Docker required)
.venv/bin/pytest tests/unit/sandbox -v

# Real Docker hardened sandbox roundtrip (requires Docker daemon & manus-sandbox:latest)
.venv/bin/pytest tests/integration/test_sandbox_docker_roundtrip.py -v

# Security escape & resource exhaustion verification
.venv/bin/pytest tests/security/test_sandbox_escape.py tests/security/test_resource_exhaustion.py -v
```
