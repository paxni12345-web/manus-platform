"""Native OOXML PPTX chart XML generator for bar, line, pie, and scatter charts.

Callers: docgen/pptx/builder.py.
Constraints: Generates DrawingML chart XML (ppt/charts/chartN.xml).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal
from xml.sax.saxutils import escape

ChartKind = Literal["bar", "line", "pie", "scatter"]


@dataclass(frozen=True, slots=True)
class ChartSeries:
    """Single data series for a native PPTX chart."""

    name: str
    values: Sequence[float]


@dataclass(frozen=True, slots=True)
class ChartDataSpec:
    """Native PPTX chart specification."""

    kind: ChartKind
    title: str
    categories: Sequence[str]
    series: Sequence[ChartSeries]


_CHART_TAG: dict[ChartKind, str] = {
    "bar": "c:barChart",
    "line": "c:lineChart",
    "pie": "c:pieChart",
    "scatter": "c:scatterChart",
}


def build_chart_xml(spec: ChartDataSpec) -> str:
    """Build DrawingML chartSpace XML for bar, line, pie, or scatter charts."""
    tag = _CHART_TAG[spec.kind]
    cat_pts = "".join(
        f'<c:pt idx="{idx}"><c:v>{escape(str(cat))}</c:v></c:pt>'
        for idx, cat in enumerate(spec.categories)
    )
    series_xml: list[str] = []
    for s_idx, ser in enumerate(spec.series):
        val_pts = "".join(
            f'<c:pt idx="{idx}"><c:v>{val}</c:v></c:pt>'
            for idx, val in enumerate(ser.values)
        )
        cat_block = (
            f'<c:cat><c:strLit><c:ptCount val="{len(spec.categories)}"/>'
            f"{cat_pts}</c:strLit></c:cat>"
        )
        val_block = (
            f'<c:val><c:numLit><c:ptCount val="{len(ser.values)}"/>'
            f"{val_pts}</c:numLit></c:val>"
        )
        series_xml.append(
            f'<c:ser><c:idx val="{s_idx}"/><c:order val="{s_idx}"/>'
            f"<c:tx><c:v>{escape(ser.name)}</c:v></c:tx>"
            f"{cat_block}{val_block}</c:ser>"
        )

    extra = '<c:barDir val="col"/>' if spec.kind == "bar" else ""
    ns_c = "http://schemas.openxmlformats.org/drawingml/2006/chart"
    ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<c:chartSpace xmlns:c="{ns_c}" xmlns:a="{ns_a}">'
        "<c:chart>"
        f"<c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:r>"
        f"<a:t>{escape(spec.title)}</a:t></a:r></a:p></c:rich></c:tx></c:title>"
        f"<c:plotArea><{tag}>{extra}{''.join(series_xml)}</{tag}></c:plotArea>"
        "</c:chart></c:chartSpace>"
    )
