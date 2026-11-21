"""DeckBuilder: build valid .pptx OOXML archives from DeckSpec/JSON.

Callers: packages/tools/pptx_create, packages/docgen/__init__.py.
Constraints: Produces valid ZIP-based .pptx with slides, theme, notes, and charts.
"""

from __future__ import annotations

import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from packages.docgen.pptx.charts import ChartDataSpec, ChartSeries, build_chart_xml
from packages.docgen.pptx.layouts import render_slide_xml
from packages.docgen.pptx.notes import SpeakerNote, build_notes_xml
from packages.docgen.pptx.themes import apply_theme_to_slide, build_theme_xml

_OOXML_REL: Final[str] = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
)
_PKG_REL: Final[str] = "http://schemas.openxmlformats.org/package/2006/relationships"
_CT_PRES: Final[str] = (
    "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"
)
_CT_THEME: Final[str] = "application/vnd.openxmlformats-officedocument.theme+xml"
_CT_SLIDE: Final[str] = (
    "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
)
_CT_NOTES: Final[str] = (
    "application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"
)
_CT_CHART: Final[str] = (
    "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
)
_CT_RELS: Final[str] = "application/vnd.openxmlformats-package.relationships+xml"


@dataclass(slots=True)
class SlideSpec:
    """Declarative specification for a single PPTX slide."""

    layout: str = "bullets"
    data: dict[str, Any] = field(default_factory=dict)
    notes: str | None = None
    chart: ChartDataSpec | None = None


@dataclass(slots=True)
class DeckSpec:
    """Declarative specification for an entire PPTX presentation."""

    title: str = "Presentation"
    theme: str = "clean-light"
    slides: list[SlideSpec] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> DeckSpec:
        """Parse a JSON/dict specification into a DeckSpec."""
        slides: list[SlideSpec] = []
        for idx, item in enumerate(raw.get("slides", [])):
            if not isinstance(item, Mapping):
                raise ValueError(f"Slide {idx} must be a mapping")
            chart_obj: ChartDataSpec | None = None
            raw_chart = item.get("chart")
            if isinstance(raw_chart, Mapping):
                series = [
                    ChartSeries(
                        name=str(s.get("name", f"Series {i + 1}")),
                        values=[float(v) for v in s.get("values", [])],
                    )
                    for i, s in enumerate(raw_chart.get("series", []))
                ]
                chart_obj = ChartDataSpec(
                    kind=raw_chart.get("kind", "bar"),
                    title=str(raw_chart.get("title", "")),
                    categories=[str(c) for c in raw_chart.get("categories", [])],
                    series=series,
                )
            slides.append(
                SlideSpec(
                    layout=str(item.get("layout", "bullets")),
                    data=dict(item.get("data", item)),
                    notes=item.get("notes"),
                    chart=chart_obj,
                )
            )
        return cls(
            title=str(raw.get("title", "Presentation")),
            theme=str(raw.get("theme", "clean-light")),
            slides=slides,
        )


def _content_types_xml(
    slide_count: int, note_indices: Sequence[int], chart_count: int
) -> str:
    overrides = [
        f'<Override PartName="/ppt/presentation.xml" ContentType="{_CT_PRES}"/>',
        f'<Override PartName="/ppt/theme/theme1.xml" ContentType="{_CT_THEME}"/>',
    ]
    for i in range(1, slide_count + 1):
        overrides.append(
            f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="{_CT_SLIDE}"/>'
        )
    for i in note_indices:
        overrides.append(
            f'<Override PartName="/ppt/notesSlides/notesSlide{i}.xml" '
            f'ContentType="{_CT_NOTES}"/>'
        )
    for i in range(1, chart_count + 1):
        overrides.append(
            f'<Override PartName="/ppt/charts/chart{i}.xml" ContentType="{_CT_CHART}"/>'
        )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        f'<Default Extension="rels" ContentType="{_CT_RELS}"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f"{''.join(overrides)}</Types>"
    )


def _root_rels_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_PKG_REL}">'
        f'<Relationship Id="rId1" Type="{_OOXML_REL}/officeDocument" '
        'Target="ppt/presentation.xml"/>'
        "</Relationships>"
    )


def _presentation_xml(slide_count: int) -> str:
    sld_ids = "".join(
        f'<p:sldId id="{255 + i}" r:id="rId{i}"/>' for i in range(1, slide_count + 1)
    )
    ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    ns_p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:presentation xmlns:a="{ns_a}" xmlns:r="{_OOXML_REL}" xmlns:p="{ns_p}">'
        f"<p:sldIdLst>{sld_ids}</p:sldIdLst>"
        '<p:sldSz cx="12192000" cy="6858000"/>'
        '<p:notesSz cx="6858000" cy="9144000"/>'
        "</p:presentation>"
    )


def _presentation_rels_xml(slide_count: int) -> str:
    rels = [
        f'<Relationship Id="rId{i}" Type="{_OOXML_REL}/slide" '
        f'Target="slides/slide{i}.xml"/>'
        for i in range(1, slide_count + 1)
    ]
    rels.append(
        f'<Relationship Id="rId{slide_count + 1}" Type="{_OOXML_REL}/theme" '
        'Target="theme/theme1.xml"/>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_PKG_REL}">'
        f"{''.join(rels)}</Relationships>"
    )


class DeckBuilder:
    """Build valid .pptx presentations from DeckSpec or dict specifications."""

    def build(self, spec: DeckSpec | Mapping[str, Any], output_path: Path) -> Path:
        """Write a .pptx archive to output_path and return the path."""
        deck = spec if isinstance(spec, DeckSpec) else DeckSpec.from_dict(spec)
        style = apply_theme_to_slide(deck.theme)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        note_indices: list[int] = []
        chart_count = 0

        with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("_rels/.rels", _root_rels_xml())
            zf.writestr("ppt/presentation.xml", _presentation_xml(len(deck.slides)))
            zf.writestr(
                "ppt/_rels/presentation.xml.rels",
                _presentation_rels_xml(len(deck.slides)),
            )
            zf.writestr("ppt/theme/theme1.xml", build_theme_xml(deck.theme))

            for idx, slide in enumerate(deck.slides, start=1):
                slide_rels: list[str] = []
                chart_r_id: str | None = None
                if slide.chart is not None:
                    chart_count += 1
                    chart_r_id = f"rId{len(slide_rels) + 1}"
                    zf.writestr(
                        f"ppt/charts/chart{chart_count}.xml",
                        build_chart_xml(slide.chart),
                    )
                    slide_rels.append(
                        f'<Relationship Id="{chart_r_id}" Type="{_OOXML_REL}/chart" '
                        f'Target="../charts/chart{chart_count}.xml"/>'
                    )
                if slide.notes:
                    note_indices.append(idx)
                    note_r_id = f"rId{len(slide_rels) + 1}"
                    zf.writestr(
                        f"ppt/notesSlides/notesSlide{idx}.xml",
                        build_notes_xml(SpeakerNote(slide_index=idx, text=slide.notes)),
                    )
                    slide_rels.append(
                        f'<Relationship Id="{note_r_id}" '
                        f'Type="{_OOXML_REL}/notesSlide" '
                        f'Target="../notesSlides/notesSlide{idx}.xml"/>'
                    )
                if slide_rels:
                    zf.writestr(
                        f"ppt/slides/_rels/slide{idx}.xml.rels",
                        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                        f'<Relationships xmlns="{_PKG_REL}">'
                        f"{''.join(slide_rels)}</Relationships>",
                    )
                zf.writestr(
                    f"ppt/slides/slide{idx}.xml",
                    render_slide_xml(
                        slide.layout, slide.data, style, chart_r_id=chart_r_id
                    ),
                )

            zf.writestr(
                "[Content_Types].xml",
                _content_types_xml(len(deck.slides), note_indices, chart_count),
            )
        return output_path
