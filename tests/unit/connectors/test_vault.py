"""Unit tests for `packages.connectors.vault`."""

from __future__ import annotations

from packages.connectors.vault import EnvelopeVault


def test_vault_encrypt_decrypt_rotate_and_safe_repr() -> None:
    vault_v1 = EnvelopeVault(
        master_keys={"k1": b"master-secret-v1"}, active_key_id="k1"
    )
    env = vault_v1.encrypt({"access_token": "super-secret-token"})
    assert env.key_id == "k1"
    assert "super-secret-token" not in repr(env)
    assert "master-secret-v1" not in repr(vault_v1)

    assert vault_v1.decrypt(env) == {"access_token": "super-secret-token"}

    vault_v2 = EnvelopeVault(
        master_keys={"k1": b"master-secret-v1", "k2": b"master-secret-v2"},
        active_key_id="k2",
    )
    assert vault_v2.decrypt(env) == {"access_token": "super-secret-token"}
    rotated = vault_v2.rotate(env)
    assert rotated.key_id == "k2"
    assert vault_v2.decrypt(rotated) == {"access_token": "super-secret-token"}
