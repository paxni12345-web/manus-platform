# Runbook: LLM Provider Outage

Mitigate upstream LLM provider outages or elevated 5xx/latency spikes in Ext2 cascade routing.

## Detection

- Circuit breaker trips (`provider_circuit_open`)
- P95 latency > 15s or error rate > 5% over 2 minutes

## Mitigation

1. Verify automatic failover to secondary provider in the cascade routing table.
2. Temporarily pin affected tier to healthy fallback model via routing config.
3. Monitor Cost Guard spend rates to ensure fallback models stay within team budgets.
