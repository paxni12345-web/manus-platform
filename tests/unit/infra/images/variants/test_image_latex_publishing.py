"""Unit checks for sandbox image variant latex_publishing."""

from __future__ import annotations

from pathlib import Path

import yaml

_IMG_DIR = Path("infra/images/variants/latex_publishing")


def test_latex_publishing_dockerfile_nonroot_and_pinned() -> None:
    raw = (_IMG_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "USER sandbox" in raw
    assert "USER root" not in raw
    assert "# pinned-dep:" in raw
    assert "sk-" not in raw and "PASSWORD" not in raw


def test_latex_publishing_manifest_constraints() -> None:
    meta = yaml.safe_load((_IMG_DIR / "manifest.yaml").read_text(encoding="utf-8"))
    assert meta["variant"] == "latex_publishing"
    assert meta["non_root_user"] == "sandbox"
    assert int(meta["target_size_mb"]) <= 1500
    assert float(meta["target_boot_s"]) <= 3.0
    assert len(meta["packages"]) >= 1
    assert len(meta["licenses"]) >= 1
