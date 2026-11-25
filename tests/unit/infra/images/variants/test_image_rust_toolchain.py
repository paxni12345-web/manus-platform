"""Unit checks for sandbox image variant rust_toolchain."""

from __future__ import annotations

from pathlib import Path

import yaml

_IMG_DIR = Path("infra/images/variants/rust_toolchain")


def test_rust_toolchain_dockerfile_nonroot_and_pinned() -> None:
    raw = (_IMG_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "USER sandbox" in raw
    assert "USER root" not in raw
    assert "# pinned-dep:" in raw
    assert "sk-" not in raw and "PASSWORD" not in raw


def test_rust_toolchain_manifest_constraints() -> None:
    meta = yaml.safe_load((_IMG_DIR / "manifest.yaml").read_text(encoding="utf-8"))
    assert meta["variant"] == "rust_toolchain"
    assert meta["non_root_user"] == "sandbox"
    assert int(meta["target_size_mb"]) <= 1500
    assert float(meta["target_boot_s"]) <= 3.0
    assert len(meta["packages"]) >= 1
    assert len(meta["licenses"]) >= 1
