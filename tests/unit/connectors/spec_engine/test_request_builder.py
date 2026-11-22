"""Unit tests for spec_engine.request_builder injection/traversal guards."""

from __future__ import annotations

import pytest

from packages.connectors.spec_engine.request_builder import (
    UnsafeRequestError,
    build_http_request,
)
from packages.connectors.spec_engine.schema import SpecToolDef


def test_build_safe_request_substitutes_and_encodes() -> None:
    tool = SpecToolDef(
        name="get_item",
        description="Get item",
        method="GET",
        path="/v1/items/{item_id}",
    )
    req = build_http_request(
        base_url="https://api.example.com/",
        tool=tool,
        args={"item_id": "abc 123", "expand": "owner"},
    )
    assert req.url == "https://api.example.com/v1/items/abc%20123"
    assert req.params == {"expand": "owner"}


@pytest.mark.parametrize(
    "bad_arg",
    [
        "../admin",
        "..%2fadmin",
        "%2e%2e/secret",
        "%252e%252e/secret",
        "https://evil.com/steal",
        "http://169.254.169.254/latest",
        "//evil.com/path",
        "foo\r\nX-Injected: 1",
    ],
)
def test_rejects_traversal_url_injection_and_crlf(bad_arg: str) -> None:
    tool = SpecToolDef(
        name="get_item",
        description="Get item",
        method="GET",
        path="/v1/items/{item_id}",
    )
    with pytest.raises(UnsafeRequestError):
        build_http_request(
            base_url="https://api.example.com",
            tool=tool,
            args={"item_id": bad_arg},
        )


def test_rejects_crlf_in_query_arg() -> None:
    tool = SpecToolDef(
        name="search",
        description="Search",
        method="GET",
        path="/v1/search",
    )
    with pytest.raises(UnsafeRequestError):
        build_http_request(
            base_url="https://api.example.com",
            tool=tool,
            args={"q": "hello%0d%0aInjected: true"},
        )
