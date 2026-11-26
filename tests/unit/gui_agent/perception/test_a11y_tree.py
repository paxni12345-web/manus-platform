"""Unit tests for `packages.gui_agent.perception.a11y_tree`."""

from __future__ import annotations

from typing import Any

from packages.contracts.gui import GuiEnvKind
from packages.gui_agent.perception.a11y_tree import A11yTreeReader


class _FakeA11yBackend:
    async def dump_tree(self, env_kind: GuiEnvKind) -> list[dict[str, Any]]:
        return [
            {
                "role": "window",
                "name": f"App ({env_kind.value})",
                "bounds": {"x": 0, "y": 0, "width": 1280, "height": 720},
                "children": [
                    {
                        "role": "button",
                        "name": "Save",
                        "bounds": {"x": 10, "y": 10, "width": 80, "height": 30},
                    },
                    {"role": "panel", "name": "Hidden", "visible": False},
                ],
            }
        ]


async def test_a11y_tree_assigns_stable_refs_within_step() -> None:
    reader = A11yTreeReader()
    backend = _FakeA11yBackend()
    tree1 = await reader.read(backend, GuiEnvKind.linux_desktop)
    tree2 = await reader.read(backend, GuiEnvKind.linux_desktop)

    flat1 = reader.flatten(tree1)
    flat2 = reader.flatten(tree2)
    assert [n.ref for n in flat1] == [n.ref for n in flat2]
    assert len(flat1) == 2
    assert flat1[1].name == "Save"
