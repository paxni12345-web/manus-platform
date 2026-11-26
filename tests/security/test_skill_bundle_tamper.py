"""Security test: tampered skill bundles and signatures are rejected."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.skills.installer import SkillInstaller, compute_bundle_sha256
from packages.skills.signing import (
    generate_ed25519_keypair,
    sign_skill_payload,
    verify_skill_signature,
)


@pytest.mark.security
def test_signed_skill_payload_tamper_rejected() -> None:
    """Modifying a signed payload, signature, or key ID fails verification."""
    priv, pub = generate_ed25519_keypair()
    trusted = {"key-1": pub}
    payload = b"name: safe-skill\nversion: 1.0.0\n"
    sig = sign_skill_payload(payload, priv)

    verify_skill_signature(payload, sig, "key-1", trusted)

    with pytest.raises(AppError) as exc_payload:
        verify_skill_signature(payload + b"# tampered", sig, "key-1", trusted)
    assert exc_payload.value.code == ErrorCode.SKILL_SIGNATURE_INVALID

    with pytest.raises(AppError) as exc_key:
        verify_skill_signature(payload, sig, "untrusted-key", trusted)
    assert exc_key.value.code == ErrorCode.SKILL_SIGNATURE_INVALID


@pytest.mark.security
def test_skill_bundle_tamper_after_hash_rejected(tmp_path: Path) -> None:
    """Modifying any file in a skill bundle after hashing is rejected on install."""
    skill_md = b"---\nname: tamper-test\ndescription: Safe\nversion: 1.0.0\n---\n# Ok\n"
    files = {"SKILL.md": skill_md, "notes.txt": b"original"}
    expected_sha = compute_bundle_sha256(files)

    tampered = {"SKILL.md": skill_md, "notes.txt": b"tampered-after-sign"}
    installer = SkillInstaller(tmp_path / "skills")
    with pytest.raises(AppError) as exc_info:
        installer.install(tampered, expected_sha256=expected_sha)
    assert exc_info.value.code == ErrorCode.SKILL_SIGNATURE_INVALID
