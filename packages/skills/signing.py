"""Ed25519 package signing and trusted key verification for skills.

Callers: packages/skills/marketplace_client.py, installer.py, and unit tests.
Constraints: Rejects untrusted keys or invalid signatures with SKILL_SIGNATURE_INVALID.
"""

from __future__ import annotations

import base64
import hashlib

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from packages.contracts.errors import AppError, ErrorCode


def compute_sha256(payload: bytes) -> str:
    """Return lowercase 64-char hex SHA-256 digest."""
    return hashlib.sha256(payload).hexdigest()


def generate_ed25519_keypair() -> tuple[bytes, bytes]:
    """Generate an Ed25519 (private_raw_bytes, public_raw_bytes) pair."""
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()
    return priv.private_bytes_raw(), pub.public_bytes_raw()


def sign_skill_payload(payload: bytes, private_key_raw: bytes) -> str:
    """Sign payload bytes and return base64-encoded Ed25519 signature."""
    priv = Ed25519PrivateKey.from_private_bytes(private_key_raw)
    sig = priv.sign(payload)
    return base64.b64encode(sig).decode("ascii")


def verify_skill_signature(
    payload: bytes,
    signature_b64: str,
    signer_key_id: str,
    trusted_public_keys: dict[str, bytes],
) -> None:
    """Verify Ed25519 signature against trusted_public_keys or raise 403."""
    pub_raw = trusted_public_keys.get(signer_key_id)
    if pub_raw is None:
        raise AppError(
            ErrorCode.SKILL_SIGNATURE_INVALID,
            f"Untrusted skill signing key: {signer_key_id!r}",
        )
    try:
        sig = base64.b64decode(signature_b64.encode("ascii"), validate=True)
        pub = Ed25519PublicKey.from_public_bytes(pub_raw)
        pub.verify(sig, payload)
    except (ValueError, InvalidSignature) as exc:
        raise AppError(
            ErrorCode.SKILL_SIGNATURE_INVALID,
            "Skill signature verification failed",
        ) from exc


__all__ = [
    "compute_sha256",
    "generate_ed25519_keypair",
    "sign_skill_payload",
    "verify_skill_signature",
]
