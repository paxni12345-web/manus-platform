"""Set-of-Marks (SoM) numeric tag assignment without label collisions."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from packages.gui_agent.types import A11yNode, BoundingBox, Point


class MarkAnnotation(BaseModel):
    """Single numbered mark overlaid on a UI element."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    mark_id: int = Field(ge=1)
    ref: str = Field(min_length=1, max_length=128)
    bounds: BoundingBox
    label_pos: Point
    label: str = Field(default="", max_length=256)


@dataclass(frozen=True, slots=True)
class SetOfMarksResult:
    """Result of assigning unique non-overlapping Set-of-Marks tags."""

    marks: tuple[MarkAnnotation, ...]
    ref_to_mark: dict[str, int]
    mark_to_ref: dict[int, str]


class SetOfMarksAnnotator:
    """Assigns unique numeric IDs and non-overlapping label positions."""

    def __init__(
        self,
        label_width: int = 24,
        label_height: int = 18,
        screen_width: int = 1280,
        screen_height: int = 720,
    ) -> None:
        self.label_width = label_width
        self.label_height = label_height
        self.screen_width = screen_width
        self.screen_height = screen_height

    def _overlaps_any(self, x: int, y: int, placed: list[BoundingBox]) -> bool:
        x2 = x + self.label_width
        y2 = y + self.label_height
        for box in placed:
            if x < box.right and x2 > box.x and y < box.bottom and y2 > box.y:
                return True
        return False

    def _place_label(self, target: BoundingBox, placed: list[BoundingBox]) -> Point:
        candidates = [
            (target.x, max(0, target.y - self.label_height)),
            (target.x, target.y),
            (target.right - self.label_width, target.y),
            (target.x, target.bottom),
        ]
        for cx, cy in candidates:
            nx = max(0, min(self.screen_width - self.label_width, cx))
            ny = max(0, min(self.screen_height - self.label_height, cy))
            if not self._overlaps_any(nx, ny, placed):
                placed.append(
                    BoundingBox(
                        x=nx,
                        y=ny,
                        width=self.label_width,
                        height=self.label_height,
                    )
                )
                return Point(x=nx, y=ny)

        # Fallback: step downward until a non-overlapping slot is found.
        nx = max(0, min(self.screen_width - self.label_width, target.x))
        ny = max(0, min(self.screen_height - self.label_height, target.y))
        while self._overlaps_any(nx, ny, placed) and (
            ny + self.label_height < self.screen_height
        ):
            ny += self.label_height
        placed.append(
            BoundingBox(x=nx, y=ny, width=self.label_width, height=self.label_height)
        )
        return Point(x=nx, y=ny)

    def annotate_nodes(self, nodes: tuple[A11yNode, ...]) -> SetOfMarksResult:
        """Assign unique 1-based marks to all nodes that have bounding boxes."""
        marks: list[MarkAnnotation] = []
        placed: list[BoundingBox] = []
        ref_to_mark: dict[str, int] = {}
        mark_to_ref: dict[int, str] = {}

        def _visit(items: tuple[A11yNode, ...]) -> None:
            for node in items:
                if node.bounds is not None and node.enabled:
                    mark_id = len(marks) + 1
                    pos = self._place_label(node.bounds, placed)
                    marks.append(
                        MarkAnnotation(
                            mark_id=mark_id,
                            ref=node.ref,
                            bounds=node.bounds,
                            label_pos=pos,
                            label=node.name or node.role,
                        )
                    )
                    ref_to_mark[node.ref] = mark_id
                    mark_to_ref[mark_id] = node.ref
                if node.children:
                    _visit(node.children)

        _visit(nodes)
        return SetOfMarksResult(
            marks=tuple(marks),
            ref_to_mark=ref_to_mark,
            mark_to_ref=mark_to_ref,
        )


__all__ = ["MarkAnnotation", "SetOfMarksAnnotator", "SetOfMarksResult"]
