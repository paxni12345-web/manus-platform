"""Tests for sandbox port policy."""

from __future__ import annotations

import pytest

from packages.sandbox.ext2.services.port_policy import PortPolicy, PortPolicyError


def test_disallowed_port_is_blocked() -> None:
    policy = PortPolicy(allowed_ports={3000, 8000}, max_open_ports=2)
    policy.open_port("sbx-1", 3000)
    assert policy.list_open_ports("sbx-1") == [3000]

    with pytest.raises(PortPolicyError):
        policy.open_port("sbx-1", 22)

    assert policy.list_open_ports("sbx-1") == [3000]
