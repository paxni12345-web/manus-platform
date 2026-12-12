"""SpecConnector implementation subclassing packages.connectors.base.Connector.

Callers: loader, fixture_runner, ConnectorRegistry, ConnectorService.
Constraints: Emits ConnectorToolDef with risk_policy, vault auth, rate_policy,
pagination, response_mapper, error_mapper, sql_guard, and untrusted output wrapping.
"""

from __future__ import annotations

from typing import Any

import httpx

from packages.connectors.base import Connector, ConnectorToolDef
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.spec_engine import request_builder as _rb
from packages.connectors.spec_engine import response_mapper as _rm
from packages.connectors.spec_engine import schema as _sc
from packages.connectors.spec_engine.auth_strategies import VaultAuthStore
from packages.connectors.spec_engine.db_driver_registry import prepare_db_execution
from packages.connectors.spec_engine.error_mapper import map_http_error
from packages.connectors.spec_engine.healthcheck import run_healthcheck
from packages.connectors.spec_engine.pagination import PageResponse, paginate_spec
from packages.connectors.spec_engine.rate_policy import SpecRatePolicy
from packages.connectors.spec_engine.risk_policy import classify_tool_risk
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


def _tool_risk(tool: _sc.SpecToolDef) -> RiskLevel:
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
        spec_file: _sc.ConnectorSpecFile,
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
    def spec_file(self) -> _sc.ConnectorSpecFile:
        """Return the underlying parsed ConnectorSpecFile."""
        return self._spec_file

    @property
    def spec(self) -> ConnectorSpec:
        """Return immutable ConnectorSpec contract metadata."""
        return self._contract_spec

    @staticmethod
    def _build_contract_spec(sf: _sc.ConnectorSpecFile) -> ConnectorSpec:
        refs = [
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
            tools=refs,
        )

    def tools(self, account: ConnectorAccount) -> list[ConnectorToolDef]:
        """Build ConnectorToolDef instances bound to the given linked account."""
        return [
            ConnectorToolDef(
                name=t.name,
                description=t.description,
                input_schema=t.input_schema,
                risk=(r := _tool_risk(t)),
                required_scopes=frozenset(t.required_scopes),
                handler=self._make_handler(t, account),
                is_read_only=t.mode == "db"
                or (t.method == "GET" and r == RiskLevel.low),
            )
            for t in self._spec_file.tools
        ]

    async def healthcheck(self, account: ConnectorAccount) -> bool:
        """Verify that the account credentials and upstream API are healthy."""
        res = await run_healthcheck(
            spec_file=self._spec_file,
            account=account,
            auth_store=self._auth_store,
            http_client=self._http_client,
        )
        return res.ok

    def _make_handler(self, tool: _sc.SpecToolDef, account: ConnectorAccount) -> Any:
        async def _handler(args: dict[str, Any]) -> str:
            if tool.mode == "db" or self._spec_file.mode == "db":
                return await self._execute_db_tool(tool, account, args)
            return await self._execute_http_tool(tool, account, args)

        return _handler

    def _format_wrapped(self, data: Any, tool: _sc.SpecToolDef) -> str:
        mapped = _rm.map_response(data, tool.response)
        max_chars = tool.response.max_chars if tool.response else 16000
        return wrap_connector_output(
            _rm.format_and_truncate(mapped, max_chars=max_chars),
            connector_id=self._spec_file.id,
            tool_name=tool.name,
        )

    def _apply_auth(
        self, account: ConnectorAccount, headers: dict[str, str], params: dict[str, Any]
    ) -> tuple[dict[str, str], dict[str, Any]]:
        if self._auth_store is None or self._spec_file.auth.type == "none":
            return headers, params
        return self._auth_store.apply_auth(
            connector_id=self._spec_file.id,
            account_id=account.id,
            auth=self._spec_file.auth,
            headers=headers,
            params=params,
        )

    def _client_pair(self) -> tuple[ConnectorHttpClient, bool]:
        if self._http_client is not None:
            return self._http_client, False
        return ConnectorHttpClient(connector_id=self._spec_file.id), True

    async def _execute_db_tool(
        self, tool: _sc.SpecToolDef, account: ConnectorAccount, args: dict[str, Any]
    ) -> str:
        pl, should_post = prepare_db_execution(
            connector_id=self._spec_file.id,
            db_config=self._spec_file.db,
            tool=tool,
            account_id=account.id,
            raw_sql=str(args.get("sql") or tool.sql_template or ""),
            has_http_client=self._http_client is not None,
        )
        if not should_post:
            return wrap_connector_output(
                pl.to_dry_run_json(),
                connector_id=self._spec_file.id,
                tool_name=tool.name,
            )
        headers, _ = self._apply_auth(account, {}, {})
        client, owns = self._client_pair()
        try:
            data, _ = await self._send_once(
                client,
                account,
                "POST",
                pl.proxy_url,
                headers,
                None,
                pl.to_request_dict(),
                tool.path,
            )
            return self._format_wrapped(data, tool)
        finally:
            if owns:
                await client.aclose()

    async def _execute_http_tool(
        self, tool: _sc.SpecToolDef, account: ConnectorAccount, args: dict[str, Any]
    ) -> str:
        built = _rb.build_http_request(
            base_url=self._spec_file.base_url, tool=tool, args=args
        )
        headers, params = self._apply_auth(
            account, dict(built.headers), dict(built.params)
        )
        client, owns_client = self._client_pair()
        pag = tool.pagination or self._spec_file.pagination
        try:
            if pag and pag.strategy != "none":
                data: Any = await self._run_paginated(
                    client, account, built, headers, params, pag
                )
            else:
                data, _ = await self._send_once(
                    client,
                    account,
                    built.method,
                    built.url,
                    headers,
                    params or None,
                    built.json_body,
                    tool.path,
                )
            return self._format_wrapped(data, tool)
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
        built: _rb.BuiltRequest,
        headers: dict[str, str],
        base_params: dict[str, Any],
        pagination: _sc.SpecPaginationConfig,
    ) -> list[Any]:
        async def _fetch(extra: dict[str, Any], next_url: str | None) -> PageResponse:
            target = next_url or built.url
            merged = {} if next_url else {**base_params, **extra}
            body, resp_headers = await self._send_once(
                client,
                account,
                built.method,
                target,
                headers,
                merged or None,
                built.json_body,
                target,
            )
            return PageResponse(body=body, headers=resp_headers)

        return (await paginate_spec(pagination, _fetch)).items


__all__ = ["SpecConnector"]
