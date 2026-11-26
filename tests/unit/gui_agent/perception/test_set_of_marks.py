"""Unit tests for `packages.gui_agent.perception.set_of_marks`."""

from __future__ import annotations

from packages.gui_agent.perception.set_of_marks import SetOfMarksAnnotator
from packages.gui_agent.types import A11yNode, BoundingBox


def test_set_of_marks_unique_and_non_overlapping() -> None:
    nodes = (
        A11yNode(
            ref="n1",
            role="button",
            name="A",
            bounds=BoundingBox(x=100, y=100, width=80, height=30),
        ),
        A11yNode(
            ref="n2",
            role="button",
            name="B",
            bounds=BoundingBox(x=102, y=102, width=80, height=30),
        ),
    )
    annotator = SetOfMarksAnnotator()
    result = annotator.annotate_nodes(nodes)
    ids = [m.mark_id for m in result.marks]
    assert len(ids) == len(set(ids)) == 2

    m1, m2 = result.marks
    overlap_x = (
        m1.label_pos.x < m2.label_pos.x + annotator.label_width
        and m1.label_pos.x + annotator.label_width > m2.label_pos.x
    )
    overlap_y = (
        m1.label_pos.y < m2.label_pos.y + annotator.label_height
        and m1.label_pos.y + annotator.label_height > m2.label_pos.y
    )
    assert not (overlap_x and overlap_y)
