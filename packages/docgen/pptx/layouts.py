"""Ten PPTX slide layouts rendered to DrawingML/PresentationML slide XML.

Callers: docgen/pptx/builder.py.
Constraints: Supports title, section, bullets, two-column, image+caption, chart,
table, quote, timeline, and comparison layouts.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any, Final
from xml.sax.saxutils import escape

from packages.docgen.common.units import inch_to_emu
from packages.docgen.pptx.themes import PptxThemeStyle


class SlideLayoutKind(StrEnum):
    """Supported PPTX slide layout identifiers."""

    title_slide = "title"
    section = "section"
    bullets = "bullets"
    two_column = "two-column"
    image_caption = "image+caption"
    chart = "chart"
    table = "table"
    quote = "quote"
    timeline = "timeline"
    comparison = "comparison"


LAYOUT_NAMES: Final[tuple[str, ...]] = tuple(k.value for k in SlideLayoutKind)


def _text_box(
    shape_id: int,
    name: str,
    rect: tuple[float, float, float, float],
    lines: Sequence[str],
    *,
    font: str,
    size_pt: int,
    color_hex: str,
    bold: bool = False,
) -> str:
    x_in, y_in, w_in, h_in = rect
    sz = size_pt * 100
    b_attr = ' b="1"' if bold else ""
    paras = "".join(
        f'<a:p><a:r><a:rPr lang="th-TH" sz="{sz}"{b_attr}>'
        f'<a:solidFill><a:srgbClr val="{color_hex}"/></a:solidFill>'
        f'<a:latin typeface="{escape(font)}"/><a:cs typeface="{escape(font)}"/>'
        f"</a:rPr><a:t>{escape(line)}</a:t></a:r></a:p>"
        for line in (lines or [""])
    )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="{escape(name)}"/>'
        "<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>"
        f'<a:xfrm><a:off x="{inch_to_emu(x_in)}" y="{inch_to_emu(y_in)}"/>'
        f'<a:ext cx="{inch_to_emu(w_in)}" cy="{inch_to_emu(h_in)}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{paras}</p:txBody></p:sp>'
    )


def _table_shape(
    shape_id: int, rows: Sequence[Sequence[str]], style: PptxThemeStyle
) -> str:
    norm_rows = rows or [["Empty"]]
    cols_count = max(len(r) for r in norm_rows)
    col_w = inch_to_emu(11.3 / max(1, cols_count))
    grid_cols = "".join(f'<a:gridCol w="{col_w}"/>' for _ in range(cols_count))
    tr_xml: list[str] = []
    for r_idx, row in enumerate(norm_rows):
        fill = style.primary_hex if r_idx == 0 else style.surface_hex
        fg = style.bg_hex if r_idx == 0 else style.text_hex
        cells: list[str] = []
        for c_idx in range(cols_count):
            val = str(row[c_idx]) if c_idx < len(row) else ""
            cells.append(
                "<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>"
                f'<a:p><a:r><a:rPr sz="1800"><a:solidFill><a:srgbClr val="{fg}"/>'
                f"</a:solidFill></a:rPr><a:t>{escape(val)}</a:t></a:r></a:p>"
                f'</a:txBody><a:tcPr><a:solidFill><a:srgbClr val="{fill}"/>'
                "</a:solidFill></a:tcPr></a:tc>"
            )
        tr_xml.append(f'<a:tr h="{inch_to_emu(0.5)}">{"".join(cells)}</a:tr>')
    return (
        f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{shape_id}" name="Table"/>'
        "<p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>"
        f'<p:xfrm><a:off x="{inch_to_emu(1.0)}" y="{inch_to_emu(1.8)}"/>'
        f'<a:ext cx="{inch_to_emu(11.3)}" cy="{inch_to_emu(4.5)}"/></p:xfrm>'
        "<a:graphic><a:graphicData "
        'uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        f"<a:tbl><a:tblPr/><a:tblGrid>{grid_cols}</a:tblGrid>"
        f"{''.join(tr_xml)}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>"
    )


def render_slide_xml(
    layout: str,
    data: Mapping[str, Any],
    style: PptxThemeStyle,
    *,
    chart_r_id: str | None = None,
) -> str:
    """Render one of the 10 supported layouts into PresentationML slide XML."""
    kind = SlideLayoutKind(layout)
    title = str(data.get("title", ""))
    subtitle = str(data.get("subtitle", ""))
    font_size = int(data.get("font_size_pt", 20))
    shapes: list[str] = []

    if kind in (SlideLayoutKind.title_slide, SlideLayoutKind.section):
        sz = 40 if kind == SlideLayoutKind.title_slide else 36
        shapes.append(
            _text_box(
                2,
                "Title",
                (1.0, 2.2, 11.3, 1.5),
                [title],
                font=style.heading_font,
                size_pt=sz,
                color_hex=style.primary_hex,
                bold=True,
            )
        )
        if subtitle:
            shapes.append(
                _text_box(
                    3,
                    "Subtitle",
                    (1.0, 3.9, 11.3, 1.2),
                    [subtitle],
                    font=style.body_font,
                    size_pt=22,
                    color_hex=style.muted_hex,
                )
            )
    else:
        shapes.append(
            _text_box(
                2,
                "Header",
                (0.8, 0.5, 11.7, 0.9),
                [title],
                font=style.heading_font,
                size_pt=28,
                color_hex=style.primary_hex,
                bold=True,
            )
        )
        if kind == SlideLayoutKind.bullets:
            bullets = [f"• {b}" for b in data.get("bullets", [])]
            shapes.append(
                _text_box(
                    3,
                    "Bullets",
                    (0.8, 1.6, 11.7, 5.2),
                    bullets,
                    font=style.body_font,
                    size_pt=font_size,
                    color_hex=style.text_hex,
                )
            )
        elif kind in (SlideLayoutKind.two_column, SlideLayoutKind.comparison):
            left = [str(x) for x in data.get("left", [])]
            right = [str(x) for x in data.get("right", [])]
            shapes.append(
                _text_box(
                    3,
                    "LeftColumn",
                    (0.8, 1.6, 5.6, 5.2),
                    left,
                    font=style.body_font,
                    size_pt=font_size,
                    color_hex=style.text_hex,
                )
            )
            shapes.append(
                _text_box(
                    4,
                    "RightColumn",
                    (6.9, 1.6, 5.6, 5.2),
                    right,
                    font=style.body_font,
                    size_pt=font_size,
                    color_hex=style.text_hex,
                )
            )
        elif kind == SlideLayoutKind.image_caption:
            caption = str(data.get("caption", data.get("alt", "")))
            img_label = f"[Image: {data.get('image_path', 'embedded')}]"
            shapes.append(
                _text_box(
                    3,
                    "ImagePlaceholder",
                    (1.0, 1.6, 11.3, 3.8),
                    [img_label],
                    font=style.body_font,
                    size_pt=font_size,
                    color_hex=style.muted_hex,
                )
            )
            shapes.append(
                _text_box(
                    4,
                    "Caption",
                    (1.0, 5.6, 11.3, 1.0),
                    [caption],
                    font=style.body_font,
                    size_pt=max(18, font_size - 2),
                    color_hex=style.text_hex,
                )
            )
        elif kind == SlideLayoutKind.chart:
            shapes.append(
                _text_box(
                    3,
                    "ChartFrame",
                    (1.0, 1.6, 11.3, 5.0),
                    [f"chart:{chart_r_id or 'inline'}"],
                    font=style.body_font,
                    size_pt=font_size,
                    color_hex=style.secondary_hex,
                )
            )
        elif kind == SlideLayoutKind.table:
            shapes.append(_table_shape(3, data.get("rows", []), style))
        elif kind == SlideLayoutKind.quote:
            quote_text = f'"{data.get("quote", "")}"'
            lines = [quote_text]
            if data.get("author"):
                lines.append(f"— {data['author']}")
            shapes.append(
                _text_box(
                    3,
                    "Quote",
                    (1.2, 2.2, 10.9, 2.8),
                    lines,
                    font=style.heading_font,
                    size_pt=26,
                    color_hex=style.accent_hex,
                )
            )
        elif kind == SlideLayoutKind.timeline:
            items = [
                f"{item.get('date', '')}: {item.get('label', '')}"
                if isinstance(item, Mapping)
                else str(item)
                for item in data.get("items", [])
            ]
            shapes.append(
                _text_box(
                    3,
                    "Timeline",
                    (0.8, 1.6, 11.7, 5.2),
                    items,
                    font=style.body_font,
                    size_pt=font_size,
                    color_hex=style.text_hex,
                )
            )

    ns_a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    ns_r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns_p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:sld xmlns:a="{ns_a}" xmlns:r="{ns_r}" xmlns:p="{ns_p}"><p:cSld>'
        f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{style.bg_hex}"/>'
        "</a:solidFill></p:bgPr></p:bg><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        f"<p:grpSpPr/>{''.join(shapes)}</p:spTree></p:cSld></p:sld>"
    )
