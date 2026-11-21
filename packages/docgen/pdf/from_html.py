"""HTML-to-PDF conversion via headless Chromium print with CSS @page support.

Callers: docgen/pdf/__init__.py, packages/tools/pdf_create.
Constraints: Timeout-guarded subprocess runner; injects @page margins if absent.
"""

from __future__ import annotations

import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

SubprocessRunner = Callable[..., subprocess.CompletedProcess[bytes]]


@dataclass(slots=True)
class HtmlPdfResult:
    """Outcome of rendering HTML to PDF via Chromium."""

    ok: bool
    output_path: Path | None = None
    error: str | None = None


def _ensure_page_css(html: str, page_size: str, margin_mm: int) -> str:
    if "@page" in html:
        return html
    style_tag = f"<style>@page {{ size: {page_size}; margin: {margin_mm}mm; }}</style>"
    if "</head>" in html:
        return html.replace("</head>", f"{style_tag}</head>", 1)
    return f"{style_tag}\n{html}"


def html_to_pdf(
    html: str,
    output_path: Path,
    *,
    page_size: str = "A4",
    margin_mm: int = 16,
    timeout_s: int = 60,
    browser_bin: str = "chromium",
    runner: SubprocessRunner | None = None,
) -> HtmlPdfResult:
    """Render html string to output_path PDF using headless Chromium."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prepared_html = _ensure_page_css(html, page_size, margin_mm)
    run_fn: SubprocessRunner = runner or subprocess.run

    with tempfile.TemporaryDirectory(prefix="docgen_html_pdf_") as tmp:
        html_file = Path(tmp) / "input.html"
        html_file.write_text(prepared_html, encoding="utf-8")
        try:
            res = run_fn(
                [
                    browser_bin,
                    "--headless",
                    "--disable-gpu",
                    "--no-sandbox",
                    f"--print-to-pdf={output_path}",
                    html_file.as_uri(),
                ],
                capture_output=True,
                timeout=timeout_s,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return HtmlPdfResult(ok=False, error=f"Chromium print failed: {exc}")

    if res.returncode != 0 or not output_path.is_file():
        err = res.stderr.decode("utf-8", errors="replace").strip()
        return HtmlPdfResult(
            ok=False, error=f"Chromium exited with {res.returncode}: {err}"
        )
    return HtmlPdfResult(ok=True, output_path=output_path)
