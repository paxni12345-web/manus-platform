"""Grader validating HTML page structure, responsiveness, screenshot, and form state.

Callers: evals/runner.py and unit tests.
Constraints: Uses BeautifulSoup locally on workspace/fixture HTML; zero network.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from evals.grader_base import (
    EvalTargetContext,
    GradeResult,
    resolve_fixture_path,
    resolve_workspace_path,
)


class WebCheckGrader:
    """Checks HTML title, h1, viewport/@media, screenshots, and form state."""

    grader_type = "web_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Inspect entry HTML or fixture URL state offline via BeautifulSoup."""
        entry = params.get("entry")
        fixture = params.get("url_fixture")
        if isinstance(entry, str) and entry.strip():
            html_path = resolve_workspace_path(ctx.workspace_dir, entry.strip())
            label = entry.strip()
        elif isinstance(fixture, str) and fixture.strip():
            html_path = resolve_fixture_path(ctx, fixture.strip())
            label = fixture.strip()
        else:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing 'entry' or 'url_fixture' parameter",
            )

        if not html_path.is_file():
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"HTML file not found: {label}",
            )

        bs4 = importlib.import_module("bs4")
        html = html_path.read_text("utf-8", errors="replace")
        soup = bs4.BeautifulSoup(html, "html.parser")
        failures: list[str] = []
        checks = 0
        passed_checks = 0

        if bool(params.get("require_title", False)):
            checks += 1
            title = soup.find("title")
            if title and title.get_text(strip=True):
                passed_checks += 1
            else:
                failures.append("missing non-empty <title>")

        if bool(params.get("require_h1", False)):
            checks += 1
            h1 = soup.find("h1")
            if h1 and h1.get_text(strip=True):
                passed_checks += 1
            else:
                failures.append("missing non-empty <h1>")

        if bool(params.get("check_responsive", False)):
            checks += 1
            vp = soup.find("meta", attrs={"name": "viewport"})
            has_media = "@media" in html or _linked_css_has_media(
                html_path.parent, soup
            )
            if vp is not None or has_media:
                passed_checks += 1
            else:
                failures.append("missing viewport meta tag or responsive @media rule")

        if bool(params.get("capture_screenshot", False)):
            checks += 1
            if _has_screenshot(ctx):
                passed_checks += 1
            else:
                failures.append("missing captured screenshot artifact")

        if bool(params.get("expect_submitted_state", False)):
            checks += 1
            if _has_submitted_state(ctx, html):
                passed_checks += 1
            else:
                failures.append("form submitted confirmation state not observed")

        if checks == 0:
            checks = 1
            passed_checks = 1 if html.strip() else 0
            if passed_checks == 0:
                failures.append("empty HTML document")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(passed_checks / checks, 4),
            notes=f"{label}: {passed_checks}/{checks} web check(s) passed"
            if passed
            else "; ".join(failures),
            details={"checks": checks, "passed": passed_checks},
        )


def _linked_css_has_media(base_dir: Path, soup: Any) -> bool:
    for link in soup.find_all("link", attrs={"rel": "stylesheet"}):
        href = link.get("href")
        if isinstance(href, str) and not href.startswith(("http://", "https://")):
            css = (base_dir / href).resolve()
            if css.is_file() and "@media" in css.read_text("utf-8", errors="replace"):
                return True
    return False


def _has_screenshot(ctx: EvalTargetContext) -> bool:
    if ctx.extra.get("screenshot"):
        return True
    return any(ctx.workspace_dir.rglob("*.png"))


def _has_submitted_state(ctx: EvalTargetContext, html: str) -> bool:
    blob = " ".join(
        [
            ctx.final_summary,
            json.dumps(list(ctx.events), ensure_ascii=False),
            json.dumps(list(ctx.tool_calls), ensure_ascii=False),
            str(ctx.extra.get("submitted_state", "")),
        ]
    ).lower()
    if any(
        tok in blob
        for tok in ("submitted", "confirmation", "confirmed", "status=submitted")
    ):
        return True
    return 'data-submitted="true"' in html.lower()
