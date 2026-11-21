"""Single-file offline HTML report, dashboard, and article builders.

Callers: packages/docgen/__init__.py.
Constraints: Uses Jinja2 templates with inline CSS and base64-encoded images.
"""

from __future__ import annotations

from packages.docgen.html_report.builder import HtmlReportBuilder, HtmlReportSpec

__all__ = ["HtmlReportBuilder", "HtmlReportSpec"]
