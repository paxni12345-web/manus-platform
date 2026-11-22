"""Unit tests for non-intrusive canary decoy placement."""

from __future__ import annotations

from packages.security.ext2.canary.placement import (
    build_decoy_plan,
    filter_normal_workspace_paths,
)
from packages.security.ext2.canary.tokens import CanaryRegistry


def test_decoy_placement_does_not_confuse_normal_workspace_listing() -> None:
    registry = CanaryRegistry()
    decoys = build_decoy_plan("org_1", registry)
    assert len(decoys) == 2

    all_paths = ["src/main.py", "README.md", *(d.relative_path for d in decoys)]
    visible = filter_normal_workspace_paths(all_paths, decoys)
    assert visible == ["src/main.py", "README.md"]

    # Decoys still trigger alerts if accessed/exfiltrated
    events = registry.scan_text("org_1", decoys[0].content, sink="file_read")
    assert len(events) == 1
