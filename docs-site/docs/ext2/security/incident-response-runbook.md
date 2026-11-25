# Ext2 Security Incident Response Runbook

Procedure for responding to suspected token leakage, unauthorized connector mutations, or webhook abuse in Ext2.

## Immediate Actions (T+0 to T+15m)

1. **Contain**: Disable the affected connector or channel in **Admin -> Security -> Kill Switch**.
2. **Revoke**: Rotate webhook secrets and revoke OAuth/API tokens for the affected tenant.
3. **Preserve Evidence**: Export immutable audit logs and event replay records for the incident window.

## Investigation & Recovery

- Verify no unapproved write/send/payment actions bypassed the approval gate.
- Re-issue fresh credentials, re-enable in `mode: ro`, and notify affected workspace admins.
