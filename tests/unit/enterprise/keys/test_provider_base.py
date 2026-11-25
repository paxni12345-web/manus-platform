"""Contract tests across all offline BYOK KeyProvider implementations."""

from __future__ import annotations

import pytest

from packages.enterprise.keys import (
    AwsKmsProvider,
    AzureKeyVaultProvider,
    GcpKmsProvider,
    HsmPkcs11Provider,
    KeyProvider,
    KeyRevokedError,
    VaultTransitProvider,
)


@pytest.mark.parametrize(
    "provider",
    [
        AwsKmsProvider(),
        GcpKmsProvider(),
        AzureKeyVaultProvider(),
        VaultTransitProvider(),
        HsmPkcs11Provider(),
    ],
)
def test_provider_contract_wrap_unwrap_rotate_revoke(provider: KeyProvider) -> None:
    key_ref = "org-1/cmk-primary"
    dek = b"0123456789abcdef0123456789abcdef"

    assert provider.is_healthy(key_ref) is True
    wrapped_v1 = provider.wrap_key(key_ref, dek)
    assert wrapped_v1.version == 1
    assert provider.unwrap_key(wrapped_v1) == dek

    new_ver = provider.rotate_key(key_ref)
    assert new_ver == 2
    wrapped_v2 = provider.wrap_key(key_ref, dek)
    assert wrapped_v2.version == 2
    assert provider.unwrap_key(wrapped_v1) == dek
    assert provider.unwrap_key(wrapped_v2) == dek

    provider.revoke_key(key_ref)
    assert provider.is_healthy(key_ref) is False
    with pytest.raises(KeyRevokedError):
        provider.unwrap_key(wrapped_v1)
