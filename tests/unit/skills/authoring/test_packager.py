"""Unit tests for packages.skills.authoring.packager."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.skills.authoring.packager import (
    package_skill,
    verify_bundle,
    write_bundle,
)
from packages.skills.authoring.scaffold import scaffold_skill


def test_package_and_verify_bundle_detects_tampering(tmp_path: Path) -> None:
    skill_dir = scaffold_skill(
        tmp_path,
        "bundle-demo",
        "Package and verify skill integrity with SHA-256 signatures.",
    )
    key = b"super-secret-signing-key"
    bundle = package_skill(skill_dir, secret_key=key)
    out_file = tmp_path / "bundle-demo.bundle.json"
    write_bundle(bundle, out_file)

    verified = verify_bundle(out_file, secret_key=key)
    assert verified.manifest.name == "bundle-demo"
    assert verified.sha256 == bundle.sha256

    # Tamper with bundle contents
    raw = json.loads(out_file.read_text(encoding="utf-8"))
    raw["files"]["SKILL.md"] = "dGFtcGVyZWQ="  # base64("tampered")
    out_file.write_text(json.dumps(raw), encoding="utf-8")

    with pytest.raises(AppError) as exc_info:
        verify_bundle(out_file, secret_key=key)
    assert exc_info.value.code == ErrorCode.SKILL_SIGNATURE_INVALID
