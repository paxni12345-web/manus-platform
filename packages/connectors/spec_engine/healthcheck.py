"""Healthcheck runner for spec-driven connectors.

Callers: SpecConnector.healthcheck, ConnectorService.
Constraints: Checks account status, required scopes, and optional ping endpoint.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from packages.connectors.http import ConnectorHttpClient
from packages.connectors.spec_engine.auth_strategies import VaultAuthStore
from packages.connectors.spec_engine.request_builder import validate_base_url
from packages.connectors.spec_engine.schema import ConnectorSpecFile
from packages.contracts.connector import ConnectorAccount, ConnectorStatus


@dataclass(frozen=True, slots=True)
class HealthcheckResult:
    """Structured healthcheck outcome for a connector account."""

    ok: bool
    status_code: int | None = None
    latency_ms: float = 0.0
    detail: str = ""


async def run_healthcheck(
    *,
    spec_file: ConnectorSpecFile,
    account: ConnectorAccount,
    auth_store: VaultAuthStore | None = None,
    http_client: ConnectorHttpClient | None = None,
) -> HealthcheckResult:
    """Verify account status, granted scopes, and optional upstream ping."""
    if account.status != ConnectorStatus.active:
        return HealthcheckResult(
            ok=False, detail=f"Account status is {account.status.value!r}"
        )

    hc = spec_file.healthcheck
    if hc and hc.required_scopes:
        missing = set(hc.required_scopes) - set(account.scopes_granted)
        if missing:
            return HealthcheckResult(
                ok=False,
                detail=f"Missing required scopes: {sorted(missing)}",
            )

    if spec_file.mode == "db":
        return HealthcheckResult(ok=True, detail="db_proxy_ready")

    if hc is None or not hc.path:
        return HealthcheckResult(ok=True, detail="no_ping_configured")

    base = validate_base_url(spec_file.base_url)
    path = hc.path if hc.path.startswith("/") else f"/{hc.path}"
    url = f"{base}{path}"

    headers: dict[str, str] = {}
    params: dict[str, str] = {}
    if auth_store is not None and spec_file.auth.type != "none":
        headers, params = auth_store.apply_auth(
            connector_id=spec_file.id,
            account_id=account.id,
            auth=spec_file.auth,
            headers=headers,
            params=params,
        )

    client = http_client or ConnectorHttpClient(connector_id=spec_file.id)
    owns_client = http_client is None
    start = time.monotonic()
    try:
        resp = await client.request(hc.method, url, headers=headers, params=params)
        latency = round((time.monotonic() - start) * 1000.0, 2)
        ok = resp.status_code in hc.expected_status
        return HealthcheckResult(
            ok=ok,
            status_code=resp.status_code,
            latency_ms=latency,
            detail="ok" if ok else f"unexpected_status:{resp.status_code}",
        )
    except Exception as exc:
        latency = round((time.monotonic() - start) * 1000.0, 2)
        return HealthcheckResult(ok=False, latency_ms=latency, detail=str(exc))
    finally:
        if owns_client:
            await client.aclose()


__all__ = ["HealthcheckResult", "run_healthcheck"]
