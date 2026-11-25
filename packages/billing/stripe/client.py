"""Pure async httpx Stripe API client with idempotency keys, timeouts, and error map.

Callers: checkout, portal, sync, and billing API routers.
Constraints: Never imports `stripe` SDK; injects `httpx.AsyncClient` for testing.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import httpx

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode


class StripeError(AppError):
    """Mapped Stripe API or transport error."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        status_code: int | None = None,
        stripe_code: str | None = None,
    ) -> None:
        super().__init__(code, message)
        self.status_code = status_code
        self.stripe_code = stripe_code


def _flatten_form(data: dict[str, Any], prefix: str = "") -> list[tuple[str, str]]:
    """Flatten nested dicts/lists into Stripe form-encoded key/value pairs."""
    items: list[tuple[str, str]] = []
    for key, val in data.items():
        if val is None:
            continue
        full_key = f"{prefix}[{key}]" if prefix else str(key)
        if isinstance(val, dict):
            items.extend(_flatten_form(val, full_key))
        elif isinstance(val, list | tuple):
            for idx, item in enumerate(val):
                items.append((f"{full_key}[{idx}]", str(item)))
        elif isinstance(val, bool):
            items.append((full_key, "true" if val else "false"))
        else:
            items.append((full_key, str(val)))
    return items


def _map_http_error(resp: httpx.Response) -> StripeError:
    """Map Stripe HTTP error responses to canonical ErrorCode."""
    status = resp.status_code
    msg = f"Stripe API error ({status})"
    stripe_code: str | None = None
    try:
        err_obj = resp.json().get("error", {})
        if isinstance(err_obj, dict):
            msg = str(err_obj.get("message") or msg)
            raw_code = err_obj.get("code")
            stripe_code = str(raw_code) if raw_code else None
    except ValueError:
        pass

    if status in (401, 403):
        code = ErrorCode.AUTH_UNAUTHORIZED
    elif status == 429:
        code = ErrorCode.RATE_LIMITED
    elif 400 <= status < 500:
        code = ErrorCode.VALIDATION_ERROR
    else:
        code = ErrorCode.INTERNAL_ERROR
    return StripeError(code, msg, status_code=status, stripe_code=stripe_code)


class StripeClient:
    """Async httpx client for Stripe REST API v1."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.stripe.com",
        timeout: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._http_client = http_client

    async def request(
        self,
        method: str,
        path: str,
        *,
        data: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Send an authenticated request to Stripe with Idempotency-Key on writes."""
        upper = method.upper()
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers: dict[str, str] = {"Authorization": f"Bearer {self.api_key}"}
        content: bytes | None = None

        if upper in {"POST", "PUT", "PATCH", "DELETE"}:
            headers["Idempotency-Key"] = idempotency_key or f"idem_{new_ulid()}"
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            content = urlencode(_flatten_form(data)).encode("utf-8")

        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=self.timeout)
        try:
            resp = await client.request(
                upper,
                url,
                headers=headers,
                params=params,
                content=content,
                timeout=self.timeout,
            )
        except httpx.TimeoutException as exc:
            raise StripeError(
                ErrorCode.INTERNAL_ERROR, f"Stripe request timed out: {exc}"
            ) from exc
        except httpx.HTTPError as exc:
            raise StripeError(
                ErrorCode.INTERNAL_ERROR, f"Stripe transport error: {exc}"
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if resp.status_code >= 400:
            raise _map_http_error(resp)
        payload = resp.json()
        if not isinstance(payload, dict):
            raise StripeError(ErrorCode.INTERNAL_ERROR, "Unexpected Stripe JSON body")
        return payload

    async def create_checkout_session(
        self,
        payload: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """POST /v1/checkout/sessions."""
        return await self.request(
            "POST",
            "/v1/checkout/sessions",
            data=payload,
            idempotency_key=idempotency_key,
        )

    async def create_portal_session(
        self,
        payload: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """POST /v1/billing_portal/sessions."""
        return await self.request(
            "POST",
            "/v1/billing_portal/sessions",
            data=payload,
            idempotency_key=idempotency_key,
        )

    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """GET /v1/subscriptions/{id}."""
        return await self.request("GET", f"/v1/subscriptions/{subscription_id}")

    async def list_invoices(
        self, customer_id: str, *, limit: int = 20
    ) -> dict[str, Any]:
        """GET /v1/invoices?customer=..."""
        return await self.request(
            "GET",
            "/v1/invoices",
            params={"customer": customer_id, "limit": limit},
        )


__all__ = ["StripeClient", "StripeError"]
