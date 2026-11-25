"""Skill packager creating signed, SHA-256-verified skill bundles.

Callers: Skill marketplace publishing and installation verification.
Constraints: Rejects tampered bundles with SKILL_SIGNATURE_INVALID; <= 300 LOC.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from pathlib import Path

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.skill import SkillManifest
from packages.skills.manifest import parse_skill_md
from packages.skills.validator import validate_skill_files


@dataclass(frozen=True, slots=True)
class SkillBundle:
    """Signed skill archive with deterministic SHA-256 digest."""

    manifest: SkillManifest
    files: dict[str, bytes]
    sha256: str
    signature: str


def _compute_bundle_sha256(files: dict[str, bytes]) -> str:
    hasher = hashlib.sha256()
    for rel_path in sorted(files):
        file_digest = hashlib.sha256(files[rel_path]).hexdigest()
        hasher.update(f"{rel_path}:{file_digest}\n".encode())
    return hasher.hexdigest()


def _sign_digest(digest: str, secret_key: bytes) -> str:
    return hmac.new(secret_key, digest.encode("utf-8"), hashlib.sha256).hexdigest()


def package_skill(skill_dir: Path, *, secret_key: bytes) -> SkillBundle:
    """Validate skill_dir and package it into a signed SkillBundle."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise AppError(ErrorCode.SKILL_INVALID_MANIFEST, "Missing SKILL.md")

    files: dict[str, bytes] = {}
    for p in sorted(skill_dir.rglob("*")):
        if p.is_file():
            files[p.relative_to(skill_dir).as_posix()] = p.read_bytes()

    digest = _compute_bundle_sha256(files)
    manifest, _ = parse_skill_md(
        files["SKILL.md"].decode("utf-8"),
        files=sorted(files),
        sha256=digest,
    )
    validate_skill_files(files, manifest)
    signature = _sign_digest(digest, secret_key)
    return SkillBundle(
        manifest=manifest,
        files=files,
        sha256=digest,
        signature=signature,
    )


def write_bundle(bundle: SkillBundle, out_path: Path) -> Path:
    """Serialize a SkillBundle to a JSON bundle file."""
    payload = {
        "manifest": bundle.manifest.model_dump(mode="json"),
        "sha256": bundle.sha256,
        "signature": bundle.signature,
        "files": {
            k: base64.b64encode(v).decode("ascii")
            for k, v in sorted(bundle.files.items())
        },
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_path


def verify_bundle(bundle_path: Path, *, secret_key: bytes) -> SkillBundle:
    """Load and verify a SkillBundle's SHA-256 digest and HMAC signature."""
    raw = json.loads(bundle_path.read_text(encoding="utf-8"))
    manifest = SkillManifest.model_validate(raw["manifest"])
    files = {
        str(k): base64.b64decode(str(v).encode("ascii"))
        for k, v in dict(raw["files"]).items()
    }
    expected_sha = _compute_bundle_sha256(files)
    if not hmac.compare_digest(expected_sha, str(raw["sha256"])):
        raise AppError(
            ErrorCode.SKILL_SIGNATURE_INVALID,
            "Skill bundle SHA-256 mismatch (tampered contents)",
        )
    expected_sig = _sign_digest(expected_sha, secret_key)
    if not hmac.compare_digest(expected_sig, str(raw["signature"])):
        raise AppError(
            ErrorCode.SKILL_SIGNATURE_INVALID,
            "Skill bundle signature verification failed",
        )
    validate_skill_files(files, manifest)
    return SkillBundle(
        manifest=manifest,
        files=files,
        sha256=expected_sha,
        signature=expected_sig,
    )


__all__ = ["SkillBundle", "package_skill", "verify_bundle", "write_bundle"]
