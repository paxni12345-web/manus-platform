"""Unit tests for packages.channels.line_ext.media_handler."""

from __future__ import annotations

import pytest

from packages.channels.line_ext.media_handler import (
    prepare_media_download,
    validate_outbound_media,
)


def test_media_handler_rejects_oversized_file() -> None:
    with pytest.raises(ValueError, match="exceeds LINE limit"):
        validate_outbound_media("file", 20 * 1024 * 1024)

    att = prepare_media_download(
        "msg-42",
        "image",
        size_bytes=1024,
        channel_access_token="tok-abc",
    )
    assert att.download_url.endswith("/msg-42/content")
    assert att.headers["Authorization"] == "Bearer tok-abc"
