"""Unit tests for scripts/rotate_keys.py."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from scripts.rotate_keys import (
    JwtVerifyError,
    load_keyring,
    main,
    rotate_keyring,
    save_keyring,
    sign_hs256_token,
    verify_hs256_token,
)


def test_rotate_keyring_grace_period_and_jwt_verification() -> None:
    """Prior active key verifies during grace period and fails once expired/pruned."""
    t0 = datetime(2026, 11, 15, 10, 0, 0, tzinfo=UTC)
    ring1 = rotate_keyring(
        None, new_kid="k1", new_secret="secret-key-material-001", now=t0
    )
    token_from_k1 = sign_hs256_token(ring1, {"sub": "user_1"}, ttl_seconds=3600, now=t0)

    t1 = t0 + timedelta(minutes=10)
    ring2 = rotate_keyring(
        ring1,
        grace_seconds=1800,
        new_kid="k2",
        new_secret="secret-key-material-002",
        now=t1,
    )
    assert ring2.active_kid == "k2"
    assert [k.status for k in ring2.keys] == ["active", "grace"]
    assert verify_hs256_token(token_from_k1, ring2, now=t1)["sub"] == "user_1"

    token_from_k2 = sign_hs256_token(ring2, {"sub": "user_2"}, ttl_seconds=3600, now=t1)
    assert verify_hs256_token(token_from_k2, ring2, now=t1)["sub"] == "user_2"

    t_expired_grace = t1 + timedelta(seconds=1801)
    with pytest.raises(JwtVerifyError, match="retired or expired"):
        verify_hs256_token(token_from_k1, ring2, now=t_expired_grace)

    ring3 = rotate_keyring(
        ring2, grace_seconds=1800, now=t_expired_grace, prune_retired=True
    )
    assert all(k.kid != "k1" for k in ring3.keys)


def test_save_load_keyring_and_cli_masks_secrets(tmp_path: Path, capsys: Any) -> None:
    """CLI persists 0600 keyring and prints public summary without raw key material."""
    kr_path = tmp_path / "secrets" / "jwt.json"
    assert load_keyring(kr_path) is None

    rc1 = main(["--keyring", str(kr_path), "--grace-hours", "24", "--json"])
    assert rc1 == 0
    out1 = json.loads(capsys.readouterr().out)
    loaded1 = load_keyring(kr_path)
    assert loaded1 is not None
    assert loaded1.active_kid == out1["active_kid"]
    assert "secret_material" not in json.dumps(out1)

    if os.name == "posix":
        assert (kr_path.stat().st_mode & 0o777) == 0o600

    rc2 = main(["--keyring", str(kr_path), "--grace-hours", "12", "--json"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert [k["status"] for k in out2["keys"]] == ["active", "grace"]

    save_keyring(loaded1, kr_path)
    assert load_keyring(kr_path) == loaded1
