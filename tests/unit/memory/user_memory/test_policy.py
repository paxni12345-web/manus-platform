"""Unit tests for prohibited memory policy checks."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.memory.user_memory.policy import check_memory_policy


def test_check_memory_policy_blocks_secrets_and_pii() -> None:
    check_memory_policy("User prefers concise bulleted summaries.")

    for bad in [
        "My OpenAI key is sk-abcdefghijklmnop1234",
        "SSN: 123-45-6789",
        "Card: 4111 1111 1111 1111",
        "password=mysecretpass",
    ]:
        with pytest.raises(AppError) as exc_info:
            check_memory_policy(bad)
        assert exc_info.value.code == ErrorCode.MEMORY_POLICY_FORBIDDEN
