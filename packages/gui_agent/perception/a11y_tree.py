"""Accessibility tree reader and normalizer for AT-SPI and uiautomator."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.contracts.gui import GuiEnvKind
from packages.gui_agent.types import A11yNode, BoundingBox


@runtime_checkable
class A11yBackend(Protocol):
    """Protocol for fetching raw accessibility tree nodes from an environment."""

    async def dump_tree(self, env_kind: GuiEnvKind) -> list[dict[str, Any]]:
        """Return raw accessibility node dictionaries for the active screen."""


def _parse_bounds(raw: dict[str, Any] | None) -> BoundingBox | None:
    if not raw:
        return None
    return BoundingBox(
        x=max(0, int(raw.get("x", 0))),
        y=max(0, int(raw.get("y", 0))),
        width=max(0, int(raw.get("width", 0))),
        height=max(0, int(raw.get("height", 0))),
    )


class A11yTreeReader:
    """Reads, prunes, and assigns step-stable refs to accessibility nodes."""

    def __init__(self, max_depth: int = 12) -> None:
        self.max_depth = max_depth

    def normalize(
        self, raw_nodes: list[dict[str, Any]], step_prefix: str = "el"
    ) -> tuple[A11yNode, ...]:
        """Convert raw a11y dictionaries into normalized `A11yNode` tuples."""
        counter = 0

        def _walk(node: dict[str, Any], depth: int) -> A11yNode | None:
            nonlocal counter
            if depth > self.max_depth:
                return None
            if node.get("visible", True) is False:
                return None
            counter += 1
            ref = f"{step_prefix}_{counter}"
            children_raw = node.get("children") or []
            children = tuple(
                child
                for c in children_raw
                if isinstance(c, dict) and (child := _walk(c, depth + 1)) is not None
            )
            role = str(node.get("role") or node.get("class") or "unknown")[:64]
            name = str(node.get("name") or node.get("text") or "")[:512]
            value = str(node.get("value") or "")[:1024]
            sensitive = bool(
                node.get("sensitive", False)
                or node.get("password", False)
                or "password" in role.lower()
            )
            return A11yNode(
                ref=ref,
                role=role,
                name=name,
                value="" if sensitive else value,
                bounds=_parse_bounds(node.get("bounds")),
                focused=bool(node.get("focused", False)),
                enabled=bool(node.get("enabled", True)),
                sensitive=sensitive,
                children=children,
            )

        result: list[A11yNode] = []
        for item in raw_nodes:
            parsed = _walk(item, 0)
            if parsed is not None:
                result.append(parsed)
        return tuple(result)

    async def read(
        self, backend: A11yBackend, env_kind: GuiEnvKind
    ) -> tuple[A11yNode, ...]:
        """Fetch raw nodes from `backend` and normalize them."""
        raw = await backend.dump_tree(env_kind)
        return self.normalize(raw)

    @staticmethod
    def flatten(nodes: tuple[A11yNode, ...]) -> tuple[A11yNode, ...]:
        """Return a depth-first flattened tuple of all nodes."""
        out: list[A11yNode] = []

        def _collect(items: tuple[A11yNode, ...]) -> None:
            for item in items:
                out.append(item)
                if item.children:
                    _collect(item.children)

        _collect(nodes)
        return tuple(out)


__all__ = ["A11yBackend", "A11yTreeReader"]
