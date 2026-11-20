# Sandbox Hardening Checklist & Verification Guide

All untrusted code execution, shell commands, Python scripts, and headless Chromium runs inside an isolated **Sandbox** (`packages/sandbox/`). This document specifies the mandatory hardening controls and how to verify them.

---

## 1. Hardening Architecture (Defense in Depth)

1. **Hardened Docker Default (`SANDBOX_PROVIDER=docker`, ADR-005)**:
   - Built from `packages/sandbox/image/Dockerfile` (Ubuntu 22.04, Python 3.12, Node 20, Chromium/Playwright, Thai fonts `Noto Sans Thai` + `Sarabun`).
   - Runs `packages/sandbox/toolserver/` as an unprivileged **non-root user** via `packages/sandbox/image/entrypoint.sh`.
   - Applies `cap_drop=ALL`, `no-new-privileges`, `seccomp.json`, read-only root filesystem, bounded writable `/workspace` + `/tmp`, and `manus_sandbox_net` bridge isolation.
2. **Pluggable MicroVM Providers (`SandboxProvider` protocol)**:
   - Optional remote providers (`packages/sandbox/providers/e2b.py`, `packages/sandbox/providers/fly.py`) provide VM-level isolation when running without local Docker (`Render`, `Lightning AI Studio`, or multi-tenant cloud).
3. **Zero-Secret Toolserver (ADR-003)**:
   - Enforced statically by `.importlinter` (`toolserver-no-db-or-secrets`): `packages/sandbox/toolserver` cannot import `packages/db` or `packages/config/secrets.py`.
   - `SEARXNG_URL`, `DATABASE_URL`, `JWT_SECRET`, S3 keys, and LLM provider keys are **never** injected into sandbox containers.

---

## 2. Hardening Checklist

| ID | Control | Implementation / File | Pass Criteria |
|---|---|---|---|
| **SH-01** | Non-root execution | `packages/sandbox/image/Dockerfile`, `entrypoint.sh`, `providers/docker.py` | Container `uid != 0`; cannot `su`/`sudo` or write outside `/workspace` & `/tmp`. |
| **SH-02** | Drop all Linux capabilities | `packages/sandbox/providers/docker.py` (`cap_drop=["ALL"]`, `no-new-privileges`) | `/proc/self/status` shows `CapEff: 0000000000000000`. |
| **SH-03** | Syscall allowlist (`seccomp`) | `packages/sandbox/image/seccomp.json` | Dangerous syscalls (`mount`, `umount2`, `ptrace`, `kexec_load`, `bpf`, `init_module`) return `EPERM`. |
| **SH-04** | Read-only root filesystem | `packages/sandbox/providers/docker.py` | Writes to `/etc`, `/usr`, `/bin` fail with `EROFS`; only `/workspace` and `/tmp` are writable. |
| **SH-05** | Strict compute & PID quotas | `packages/sandbox/resource_limits.py`, `packages/contracts/sandbox.py` | Defaults: `cpu_cores=1.0`, `memory_mb=1024`, `disk_mb=4096`, `pids_limit=128`, `cmd_timeout_s=120`. Fork bombs fail cleanly without impacting host/sibling sandboxes. |
| **SH-06** | No `docker.sock` in prod workers | `infra/docker-compose.yml` vs `infra/docker-compose.override.yml` | Production `worker` container has no `/var/run/docker.sock` mount; `ls /var/run/docker.sock` fails inside worker & sandbox. |
| **SH-07** | Ephemeral sandbox auth token | `packages/sandbox/tokens.py`, `toolserver/auth.py` | `toolserver` rejects unauthenticated requests (`401`); tokens are bound to `(sandbox_id, task_id)` and checked in constant time. |
| **SH-08** | Workspace path containment | `packages/security/path_guard.py`, `toolserver/routers/files.py` | Symlinks pointing to `/etc/passwd`, `../` traversal, NUL bytes, and leading `/` are rejected with `PATH_TRAVERSAL` (`422`). |
| **SH-09** | Network egress & SSRF isolation | `packages/sandbox/network_policy.py`, `packages/security/egress_policy.py`, `ssrf_guard.py` | `DEFAULT_DENY_CIDRS` blocks `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `127.0.0.0/8`, `::1/128`, `fc00::/7`, `fe80::/10`; sandbox cannot reach `postgres`, `redis`, `minio`, or `searxng` on `backend` network. |
| **SH-10** | Zero secrets & admin URLs in sandbox | `packages/sandbox/manager.py`, `packages/security/secret_scrubber.py` | `env` inside sandbox has zero DB/LLM/S3/`SEARXNG_URL`/`SEARXNG_SECRET_KEY` values. |
| **SH-11** | Lifecycle TTLs & port proxy expiry | `packages/sandbox/reaper.py`, `port_proxy.py`, `scripts/cleanup_sandboxes.py` | Idle TTL `900s` (snapshot + stop), Hard TTL `14400s` (delete); `expose_port` signed URLs expire after `4h` or immediately on sandbox stop. |
| **SH-12** | Non-Docker cloud fallback safety | `infra/lightning/start.sh`, `infra/render/render.yaml` | Render & multi-tenant Lightning AI Studio deployments use remote `e2b`/`fly` (or TLS `DOCKER_HOST`); single-user local subprocess fallback is blocked when `DEV_SINGLE_USER_BYPASS=false`. |

---

## 3. Automated Security & Integration Verification

Run the automated test suites before every release and in `.github/workflows/security.yml`:

```bash
# 1. Static import-boundary check (verifies toolserver-no-db-or-secrets)
.venv/bin/lint-imports

# 2. Full security suite (0 failures allowed)
.venv/bin/pytest -m security -v
# Includes:
#   tests/security/test_sandbox_escape.py
#   tests/security/test_path_traversal.py
#   tests/security/test_ssrf.py
#   tests/security/test_secret_leak.py
#   tests/security/test_resource_exhaustion.py
#   tests/security/test_prompt_injection_web.py
#   tests/security/test_authz_idor.py

# 3. Hardened Docker sandbox integration roundtrip
.venv/bin/pytest tests/integration/test_sandbox_docker_roundtrip.py -v

# 4. Container image vulnerability scan (CI security workflow)
trivy image --severity HIGH,CRITICAL manus-sandbox:latest
```

---

## 4. Manual Spot-Check Against a Running Sandbox Container

To manually verify container runtime flags on a staging Docker host:

```bash
CID=$(docker ps --filter "ancestor=manus-sandbox:latest" -q | head -n1)

# Check non-root UID & zero capabilities
docker exec "$CID" id
docker exec "$CID" grep CapEff /proc/self/status

# Verify read-only rootfs (must fail with Read-only file system)
docker exec "$CID" touch /etc/should_fail 2>&1 || true

# Verify docker.sock & internal secrets are absent
docker exec "$CID" sh -c 'test ! -e /var/run/docker.sock && env | grep -iE "SEARXNG|ANTHROPIC|DATABASE_URL|JWT_SECRET" || echo "OK: clean"'

# Verify metadata IP & internal backend services are unreachable
docker exec "$CID" python3 -c "
import urllib.request
for u in ['http://169.254.169.254/latest/meta-data/', 'http://postgres:5432']:
    try:
        urllib.request.urlopen(u, timeout=2)
        raise SystemExit(f'FAIL: reached {u}')
    except Exception as e:
        print('BLOCKED:', u, type(e).__name__)
"
```
