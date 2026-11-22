"""SpecConnector implementation subclassing packages.connectors.base.Connector.

Callers: loader, fixture_runner, ConnectorRegistry, ConnectorService.
Constraints: Emits ConnectorToolDef with risk_policy, vault auth, rate_policy,
pagination, response_mapper, error_mapper, sql_guard, and untrusted output wrapping.
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.spec_engine.auth_strategies import VaultAuthStore
from packages.connectors.spec_engine.db_driver_registry import build_proxy_payload
from packages.connectors.spec_engine.error_mapper import map_http_error
from packages.connectors.spec_engine.healthcheck import run_healthcheck
from packages.connectors.spec_engine.pagination import PageResponse, paginate_spec
from packages.connectors.spec_engine.rate_policy import SpecRatePolicy
from packages.connectors.spec_engine.request_builder import build_http_request
from packages.connectors.spec_engine.response_mapper import (
    format_and_truncate,
    map_response,
)
from packages.connectors.spec_engine.risk_policy import classify_tool_risk
from packages.connectors.spec_engine.schema import (
    ConnectorSpecFile,
    SpecPaginationConfig,
    SpecToolDef,
)
from packages.connectors.spec_engine.sql_guard import guard_readonly_sql
from packages.contracts.connector import (
    ConnectorAccount,
    ConnectorAuthType,
    ConnectorSpec,
    ConnectorToolRef,
)
from packages.contracts.tool import RiskLevel
from packages.security.untrusted_wrapper import wrap_connector_output

_AUTH_MAP = {
    "oauth2": ConnectorAuthType.oauth2,
    "bot_token": ConnectorAuthType.bot_token,
}


def _parse_response_body(resp: httpx.Response) -> Any:
    if not resp.content:
        return {}
    try:
        return resp.json()
    except ValueError:
        return resp.text


def _tool_risk(tool: SpecToolDef) -> RiskLevel:
    eff_method = "GET" if tool.mode == "db" else tool.method
    return classify_tool_risk(
        eff_method,
        name=tool.name,
        path=tool.path,
        explicit_risk=tool.risk,
        requires_approval=tool.requires_approval,
    )


class SpecConnector(Connector):
    """Runtime Connector backed by a declarative ConnectorSpecFile."""

    def __init__(
        self,
        spec_file: ConnectorSpecFile,
        *,
        auth_store: VaultAuthStore | None = None,
        http_client: ConnectorHttpClient | None = None,
        rate_policy: SpecRatePolicy | None = None,
    ) -> None:
        self._spec_file = spec_file
        self._auth_store = auth_store
        self._http_client = http_client
        self._rate_policy = rate_policy or SpecRatePolicy(spec_file.rate_limit)
        self._contract_spec = self._build_contract_spec(spec_file)

    @property
    def spec_file(self) -> ConnectorSpecFile:
        """Return the underlying parsed ConnectorSpecFile."""
        return self._spec_file

    @property
    def spec(self) -> ConnectorSpec:
        """Return immutable ConnectorSpec contract metadata."""
        return self._contract_spec

    @staticmethod
    def _build_contract_spec(sf: ConnectorSpecFile) -> ConnectorSpec:
        tool_refs = [
            ConnectorToolRef(
                name=t.name,
                description=t.description,
                risk=_tool_risk(t).value,
                required_scopes=frozenset(t.required_scopes),
            )
            for t in sf.tools
        ]
        return ConnectorSpec(
            id=sf.id,
            name=sf.name,
            auth_type=_AUTH_MAP.get(sf.auth.type, ConnectorAuthType.api_key),
            scopes=frozenset(sf.auth.scopes),
            tools=tool_refs,
        )

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build ConnectorToolDef instances bound to the given linked account."""
        defs: list[ConnectorToolDef] = []
        for tool in self._spec_file.tools:
            risk = _tool_risk(tool)
            is_read_only = tool.mode == "db" or (
                tool.method == "GET" and risk == RiskLevel.low
            )
            defs.append(
                ConnectorToolDef(
                    name=tool.name,
                    description=tool.description,
                    input_schema=tool.input_schema,
                    risk=risk,
                    required_scopes=frozenset(tool.required_scopes),
                    handler=self._make_handler(tool, account),
                    is_read_only=is_read_only,
                )
            )
        return defs

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify that the account credentials and upstream API are healthy."""
        return (
            await run_healthcheck(
                spec_file=self._spec_file,
                account=account,
                auth_store=self._auth_store,
                http_client=self._http_client,
            )
        ).ok

    def _make_handler(self, tool: SpecToolDef, account: ConnectorAccount) -> Any:
        async def _handler(args: dict[str, Any]) -> str:
            if tool.mode == "db" or self._spec_file.mode == "db":
                return await self._execute_db_tool(tool, account, args)
            return await self._execute_http_tool(tool, account, args)

        return _handler

    async def _execute_db_tool(
        self, tool: SpecToolDef, account: ConnectorAccount, args: dict[str, Any]
    ) -> str:
        raw_sql = str(args.get("sql") or tool.sql_template or "")
        db_cfg = self._spec_file.db
        if db_cfg is None:
            raise ValueError(f"Connector {self._spec_file.id!r} missing db config")
        guarded = guard_readonly_sql(
            raw_sql,
            max_rows=min(tool.db_max_rows, db_cfg.max_rows),
            timeout_s=min(tool.db_timeout_s, db_cfg.timeout_s),
        )
        payload = build_proxy_payload(
            db_config=db_cfg, query=guarded, account_id=account.id
        )
        body = json.dumps(
            {
                "sql": payload.sql,
                "proxy_url": payload.proxy_url,
                "engine": payload.engine,
                "max_rows": payload.max_rows,
                "timeout_s": payload.timeout_s,
            }
        )
        return wrap_connector_output(
            body, connector_id=self._spec_file.id, tool_name=tool.name
        )

    async def _execute_http_tool(
        self, tool: SpecToolDef, account: ConnectorAccount, args: dict[str, Any]
    ) -> str:
        built = build_http_request(
            base_url=self._spec_file.base_url, tool=tool, args=args
        )
        headers, params = dict(built.headers), dict(built.params)
        if self._auth_store is not None and self._spec_file.auth.type != "none":
            headers, params = self._auth_store.apply_auth(
                connector_id=self._spec_file.id,
                account_id=account.id,
                auth=self._spec_file.auth,
                headers=headers,
                params=params,
            )

        client = self._http_client or ConnectorHttpClient(
            connector_id=self._spec_file.id
        )
        owns_client = self._http_client is None
        pagination = tool.pagination or self._spec_file.pagination
        try:
            if pagination and pagination.strategy != "none":
                result_data: Any = await self._run_paginated(
                    client,
                    account,
                    built.method,
                    built.url,
                    headers,
                    params,
                    built.json_body,
                    pagination,
                )
            else:
                result_data, _ = await self._send_once(
                    client,
                    account,
                    built.method,
                    built.url,
                    headers,
                    params or None,
                    built.json_body,
                    tool.path,
                )
            mapped = map_response(result_data, tool.response)
            max_chars = tool.response.max_chars if tool.response else 16000
            formatted = format_and_truncate(mapped, max_chars=max_chars)
            return wrap_connector_output(
                formatted, connector_id=self._spec_file.id, tool_name=tool.name
            )
        finally:
            if owns_client:
                await client.aclose()

    async def _send_once(
        self,
        client: ConnectorHttpClient,
        account: ConnectorAccount,
        method: str,
        url: str,
        headers: dict[str, str],
        params: dict[str, Any] | None,
        json_body: Any,
        resource: str,
    ) -> tuple[Any, dict[str, str]]:
        await self._rate_policy.acquire(self._spec_file.id, account.id)
        resp = await client.request(
            method, url, headers=headers, params=params, json_body=json_body
        )
        resp_headers = dict(resp.headers)
        await self._rate_policy.update_from_headers(
            self._spec_file.id, account.id, resp_headers
        )
        body = _parse_response_body(resp)
        if resp.status_code >= 400:
            raise map_http_error(
                connector_id=self._spec_file.id,
                status_code=resp.status_code,
                headers=resp_headers,
                body=body,
                mapping=self._spec_file.errors,
                resource=resource,
            )
        return body, resp_headers

    async def _run_paginated(
        self,
        client: ConnectorHttpClient,
        account: ConnectorAccount,
        method: str,
        base_url: str,
        headers: dict[str, str],
        base_params: dict[str, Any],
        json_body: Any,
        pagination: SpecPaginationConfig,
    ) -> list[Any]:
        async def _fetch(extra: dict[str, Any], next_url: str | None) -> PageResponse:
            target = next_url or base_url
            merged = {} if next_url else {**base_params, **extra}
            body, resp_headers = await self._send_once(
                client,
                account,
                method,
                target,
                headers,
                merged or None,
                json_body,
                target,
            )
            return PageResponse(body=body, headers=resp_headers)

        return (await paginate_spec(pagination, _fetch)).items


__all__ = ["SpecConnector"]
