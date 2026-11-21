"""Unit tests for packages/orgs/byok.py."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.byok import ByokVault


def test_byok_encrypts_and_redacts_api_key() -> None:
    org_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    owner = Member(org_id=org_id, user_id=UserId("u-owner"), role=Role.owner)
    member = Member(org_id=org_id, user_id=UserId("u-mem"), role=Role.member)
    vault = ByokVault("super-secret-master-key-for-tests")

    secret = "sk-ant-api03-supersecretvalue99"
    cred = vault.set_key(owner, "anthropic", secret)
    assert secret not in repr(cred)
    assert secret not in str(cred)
    assert vault.get_decrypted_key(org_id, "anthropic") == secret

    with pytest.raises(AppError) as exc_info:
        vault.set_key(member, "openai", "sk-test-12345678")
    assert exc_info.value.code == ErrorCode.ORG_PERMISSION_DENIED

    vault.delete_key(owner, "anthropic")
    assert vault.get_decrypted_key(org_id, "anthropic") is None
