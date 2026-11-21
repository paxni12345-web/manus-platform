"""Single-file offline HTML report builder with inline CSS and base64 images.

Callers: docgen/html_report/__init__.py, packages/docgen/__init__.py.
Constraints: Uses Jinja2 autoescape=True; embeds local images as data URIs.
"""

from __future__ import annotations

import base64
import mimetypes
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from jinja2 import Environment, FileSystemLoader, select_autoescape

from packages.docgen.common.theme import get_theme

_TEMPLATES_DIR: Final[Path] = Path(__file__).resolve().parent / "templates"
HTML_TEMPLATES: Final[dict[str, str]] = {
    "report": "report.html.j2",
    "dashboard": "dashboard.html.j2",
    "article": "article.html.j2",
}


@dataclass(slots=True)
class HtmlReportSpec:
    """Declarative specification for an offline single-file HTML report."""

    title: str = "Report"
    subtitle: str = ""
    template: str = "report"
    theme: str = "clean-light"
    toc: bool = True
    kpis: list[dict[str, Any]] = field(default_factory=list)
    sections: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> HtmlReportSpec:
        """Parse a mapping into an HtmlReportSpec."""
        return cls(
            title=str(raw.get("title", "Report")),
            subtitle=str(raw.get("subtitle", "")),
            template=str(raw.get("template", "report")),
            theme=str(raw.get("theme", "clean-light")),
            toc=bool(raw.get("toc", True)),
            kpis=[dict(k) for k in raw.get("kpis", []) if isinstance(k, Mapping)],
            sections=[
                dict(s) for s in raw.get("sections", []) if isinstance(s, Mapping)
            ],
        )


def _encode_image_data_uri(image_path: Path) -> str | None:
    if not image_path.is_file():
        return None
    mime, _ = mimetypes.guess_type(str(image_path))
    mime = mime or "image/png"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


class HtmlReportBuilder:
    """Render self-contained offline HTML reports using Jinja2 templates."""

    def __init__(self) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_DIR)),
            autoescape=select_autoescape(["html", "j2"]),
        )

    def render_html(self, spec: HtmlReportSpec | Mapping[str, Any]) -> str:
        """Render spec to a self-contained HTML string."""
        report = (
            spec if isinstance(spec, HtmlReportSpec) else HtmlReportSpec.from_dict(spec)
        )
        tpl_name = HTML_TEMPLATES.get(report.template.strip().lower())
        if tpl_name is None:
            raise ValueError(
                f"Unknown HTML template {report.template!r}. "
                f"Available: {', '.join(HTML_TEMPLATES)}"
            )
        theme = get_theme(report.theme)
        prepared_sections: list[dict[str, Any]] = []
        for sec in report.sections:
            item = dict(sec)
            img = item.get("image_path")
            if img and not item.get("image_data_uri"):
                uri = _encode_image_data_uri(Path(str(img)))
                if uri:
                    item["image_data_uri"] = uri
            prepared_sections.append(item)

        template = self._env.get_template(tpl_name)
        return template.render(
            title=report.title,
            subtitle=report.subtitle,
            theme=theme,
            toc=report.toc,
            kpis=report.kpis,
            sections=prepared_sections,
        )

    def build(
        self, spec: HtmlReportSpec | Mapping[str, Any], output_path: Path
    ) -> Path:
        """Write rendered HTML report to output_path."""
        html = self.render_html(spec)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding="utf-8")
        return output_path
