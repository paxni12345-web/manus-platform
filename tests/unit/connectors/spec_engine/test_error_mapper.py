"""Unit tests for spec_engine.error_mapper."""

from __future__ import annotations

from packages.connectors.errors import (
    AuthRequiredError,
    NotFoundError,
    ProviderDownError,
    RateLimitedError,
    ScopeInsufficientError,
    TokenExpiredError,
)
from packages.connectors.spec_engine.error_mapper import map_http_error
from packages.connectors.spec_engine.schema import SpecErrorMapping


def test_maps_standard_http_error_statuses() -> None:
    assert isinstance(
        map_http_error(connector_id="c1", status_code=401), AuthRequiredError
    )
    assert isinstance(
        map_http_error(
            connector_id="c1",
            status_code=401,
            body={"message": "Token expired"},
            mapping=SpecErrorMapping(message_field="message"),
        ),
        TokenExpiredError,
    )
    assert isinstance(
        map_http_error(connector_id="c1", status_code=403), ScopeInsufficientError
    )
    assert isinstance(map_http_error(connector_id="c1", status_code=404), NotFoundError)
    rate_err = map_http_error(
        connector_id="c1", status_code=429, headers={"Retry-After": "12"}
    )
    assert isinstance(rate_err, RateLimitedError)
    assert rate_err.retry_after_s == 12.0
    assert isinstance(
        map_http_error(connector_id="c1", status_code=503), ProviderDownError
    )
