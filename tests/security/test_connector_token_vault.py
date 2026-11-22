"""Security test: connector token envelope encryption, rotation, no plaintext leak."""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from packages.connectors.vault import EnvelopeVault


@pytest.mark.security
def test_connector_token_vault_encrypts_rotates_and_redacts_repr() -> None:
    k1 = Fernet.generate_key()
    k2 = Fernet.generate_key()
    vault = EnvelopeVault(master_keys={"k1": k1}, active_key_id="k1")

    secret_token = "ya29.super-secret-oauth-token"
    payload = {"access_token": secret_token}
    env = vault.encrypt(payload)
    assert secret_token not in repr(env)
    assert secret_token.encode() not in env.ciphertext

    rotated_vault = EnvelopeVault(master_keys={"k1": k1, "k2": k2}, active_key_id="k2")
    assert rotated_vault.decrypt(env) == payload
    new_env = rotated_vault.rotate(env)
    assert new_env.key_id == "k2"
    assert rotated_vault.decrypt(new_env) == payload
