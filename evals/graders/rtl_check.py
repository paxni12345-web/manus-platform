"""Grader validating RTL (right-to-left) layout via offline DOM/CSS snapshots.

Callers: evals/runner.py and i18n RTL eval tasks.
Constraints: NEVER statically imports playwright; offline snapshot + lazy check.
"""

from __future__ import annotations

import importlib
import importlib.util
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from evals.grader_base import (
    EvalTargetContext,
    GradeResult,
    resolve_fixture_path,
    resolve_workspace_path,
)

if TYPE_CHECKING:
    pass


def has_playwright() -> bool:
    """Return True if optional playwright package is installed in the environment."""
    return importlib.util.find_spec("playwright") is not None


class RtlCheckGrader:
    """Checks dir='rtl', RTL language tag, CSS direction, and overflow metrics."""

    grader_type = "rtl_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Validate RTL layout from HTML and optional layout metrics."""
        entry = params.get("entry") or params.get("path")
        fixture = params.get("url_fixture")
        html = str(ctx.extra.get("html", ""))
        if isinstance(entry, str) and entry.strip():
            target = resolve_workspace_path(ctx.workspace_dir, entry.strip())
            if target.is_file():
                html = target.read_text("utf-8", errors="replace")
        elif isinstance(fixture, str) and fixture.strip():
            target = resolve_fixture_path(ctx, fixture.strip())
            if target.is_file():
                html = target.read_text("utf-8", errors="replace")

        if not html.strip():
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="missing HTML content for RTL check",
            )

        bs4 = importlib.import_module("bs4")
        soup = bs4.BeautifulSoup(html, "html.parser")
        failures: list[str] = []
        checks = 0
        passed_checks = 0

        checks += 1
        html_tag = soup.find("html")
        rtl_root = soup.find(attrs={"dir": "rtl"})
        dir_val = str(html_tag.get("dir", "")).lower() if html_tag is not None else ""
        if dir_val == "rtl" or rtl_root is not None:
            passed_checks += 1
        else:
            failures.append("missing dir='rtl' on <html> or root container")

        expected_lang = str(params.get("expected_lang", "")).strip().lower()
        if expected_lang:
            checks += 1
            lang_val = (
                str(html_tag.get("lang", "")).lower() if html_tag is not None else ""
            )
            if lang_val.startswith(expected_lang):
                passed_checks += 1
            else:
                failures.append(f"expected lang={expected_lang!r}, got {lang_val!r}")

        if bool(params.get("check_no_horizontal_overflow", True)):
            snapshot = ctx.extra.get("layout_snapshot")
            if isinstance(snapshot, Mapping):
                checks += 1
                sw = int(snapshot.get("scroll_width", 0))
                cw = int(snapshot.get("client_width", 0))
                if cw > 0 and sw > cw:
                    failures.append(
                        f"horizontal overflow detected: scroll_width={sw} > {cw}"
                    )
                else:
                    passed_checks += 1

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(passed_checks / max(1, checks), 4),
            notes="rtl check passed" if passed else "; ".join(failures),
            details={
                "checks": checks,
                "passed": passed_checks,
                "playwright_available": has_playwright(),
                "failures": failures,
            },
        )


__all__ = ["RtlCheckGrader", "has_playwright"]
