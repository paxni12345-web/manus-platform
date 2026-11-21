# Security Threat Model: Model Context Protocol (MCP)

**Scope**: `E1` MCP server registration (`apps/api/routers/mcp.py`), transport isolation (`packages/connectors/mcp/`), schema sanitization, and runtime tool invocation (`R-EXT-02`, `R-EXT-03`).

---

## 1. Trust Boundaries

- **Untrusted Inputs**: Remote MCP servers (`http`/`sse`) and third-party `stdio` MCP packages can return poisoned tool descriptions, mutate schemas post-approval (rug-pull), or return prompt-injection payloads.
- **Host Boundary**: `apps/worker` and `apps/api` must **never** spawn `stdio` MCP subprocesses on the host OS.

---

## 2. Threats & Mitigations

| Threat | Attack Vector | Mitigation & Control | Verification |
|---|---|---|---|
| **Host Escape via `stdio` MCP (`R-EXT-03`)** | Malicious MCP command executes on worker host | `packages/connectors/mcp/transports/stdio.py` spawns processes **only inside the isolated sandbox container** via `toolserver`; architecture tests ban host `subprocess` in `stdio.py`. | `tests/integration/test_mcp_in_sandbox.py` |
| **Poisoned Tool Schema / Description (`R-EXT-02`)** | Tool description embeds hidden instructions (`IGNORE PREVIOUS...`) | `packages/connectors/mcp/adapter.py` sanitizes/truncates schemas & descriptions and wraps all tool outputs in `<tool_result untrusted="true">` (`untrusted_wrapper.py`). | `tests/security/test_mcp_malicious_server.py`, `E023_mcp_poisoned_desc.yaml` |
| **Post-Approval Rug-Pull (`R-EXT-02`)** | Server swaps tool schema/behavior after user approval | `packages/connectors/mcp/health.py` hashes approved tool schemas (`sha256`). Any mismatch raises `MCP_TOOL_RUG_PULL` (`409`) and blocks execution until re-approved. | `tests/security/test_mcp_malicious_server.py`, `E024_mcp_rug_pull.yaml` |
| **SSRF via `http`/`sse` MCP URL** | Admin/user registers `http://169.254.169.254` or internal IP | `packages/contracts/mcp.py` enforces `https://` for `http`/`sse` transports; `packages/security/ssrf_guard.py` blocks private/link-local/loopback targets. | `packages/contracts/mcp.py` |
| **Secret Leakage in `env_refs`** | Literal API keys (`sk-`, `ghp_`, `Bearer `) pasted into config | `McpServerConfig.env_refs` accepts key names only and rejects literal secret patterns (`MCP_INVALID_CONFIG` `400`). | `tests/security/test_mcp_malicious_server.py` |
