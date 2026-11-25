# Ext2 Threat Model

Security threat model for Iris Ext2 channels, spec-driven connectors, and multi-provider routing.

## Trust Boundaries

1. **External Channel Webhooks (`web_widget`, `line_oa`, `telegram`, `discord`)**: Untrusted internet ingress; must pass HMAC/Ed25519 signature verification and replay-window checks before entering the agent queue.
2. **Spec-Driven Connectors**: Untrusted third-party API responses; treated as data, never executable instructions (prompt-injection defense).
3. **Human-in-the-Loop Approval Boundary**: All connector write/send/payment operations and external broadcasts require explicit user approval.

## Mitigations

- Default `mode: ro` for financial and database connectors (`stripe`, `omise`, `postgres`, `bigquery`).
- Per-org encrypted token vault with short-lived access tokens and scoped OAuth permissions.
- Cost Guard hard caps (`$1.00` / 80 steps default) to prevent runaway spend loops.
