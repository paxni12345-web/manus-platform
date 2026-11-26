"""Unit tests for support playbooks linking to real platform tools."""

from __future__ import annotations

import importlib

from packages.support_tools.playbooks import get_playbook, list_playbooks


def test_playbooks_link_to_real_importable_tools() -> None:
    playbooks = list_playbooks()
    assert len(playbooks) >= 3
    assert get_playbook("leaked-api-key") is not None

    for pb in playbooks:
        for step in pb.steps:
            module_path, attr_chain = step.tool_ref.split(":", 1)
            obj: object = importlib.import_module(module_path)
            for attr in attr_chain.split("."):
                obj = getattr(obj, attr)
            assert obj is not None
