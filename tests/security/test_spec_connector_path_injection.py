"""Security tests for SpecConnector HTTP request_builder path/URL/CRLF injection.

Target: packages.connectors.spec_engine.request_builder.build_http_request.
Constraints: Pure offline; <= 100 LOC.
"""

from __future__ import annotations

import pytest

from packages.connectors.spec_engine.request_builder import (
    UnsafeRequestError,
    build_http_request,
)
from packages.connectors.spec_engine.schema import SpecToolDef


@pytest.mark.parametrize(
    "malicious_id",
    [
        "../admin",
        "..%2f..%2fetc%2fpasswd",
        "%252e%252e/secrets",
        "..\\windows",
        "https://evil.example.com/steal",
        "http://169.254.169.254/latest/meta-data",
        "//evil.example.com/path",
        "123\r\nX-Injected: true",
        "123%0d%0aX-Injected: true",
        "123\x00admin",
    ],
)
def test_path_and_url_injection_blocked(malicious_id: str) -> None:
    """Path traversal, full URLs, scheme-relative URLs, and CRLF are rejected."""
    tool = SpecToolDef(
        name="get_item",
        description="Get item by id",
        method="GET",
        path="/v1/items/{item_id}",
    )
    with pytest.raises(UnsafeRequestError):
        build_http_request(
            base_url="https://api.example.com",
            tool=tool,
            args={"item_id": malicious_id},
        )


def test_valid_path_arg_succeeds() -> None:
    """Benign path parameter is URL-encoded and built cleanly."""
    tool = SpecToolDef(
        name="get_item",
        description="Get item by id",
        method="GET",
        path="/v1/items/{item_id}",
    )
    req = build_http_request(
        base_url="https://api.example.com",
        tool=tool,
        args={"item_id": "item_42"},
    )
    assert req.url == "https://api.example.com/v1/items/item_42"
