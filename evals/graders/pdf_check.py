"""Grader validating PDF readability, minimum page count, text, and Thai glyphs.

Callers: evals/runner.py and unit tests.
Constraints: Uses pypdf locally on workspace PDF files; zero live network calls.
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, resolve_workspace_path

_THAI_RE = re.compile(r"[\u0e00-\u0e7f]")
_TOFU_CHARS = ("\ufffd", "\u25a1")


class PdfCheckGrader:
    """Validates PDF page count, text presence, Thai script coverage, and no tofu."""

    grader_type = "pdf_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Inspect a workspace PDF using pypdf and score all configured checks."""
        raw_path = str(params.get("path", "")).strip()
        if not raw_path:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing 'path' parameter",
            )
        pdf_path = resolve_workspace_path(ctx.workspace_dir, raw_path)
        if not pdf_path.is_file():
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"PDF file not found: {raw_path}",
            )

        pypdf = importlib.import_module("pypdf")
        try:
            reader = pypdf.PdfReader(str(pdf_path))
            pages_text = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"Failed to parse PDF: {exc}",
            )

        full_text = "\n".join(pages_text)
        page_count = len(reader.pages)
        min_pages = int(params.get("min_pages", 1))
        require_text = bool(params.get("require_text", False))
        require_thai = bool(params.get("require_thai_glyphs", False))
        no_tofu = bool(params.get("no_tofu_glyphs", False))

        failures: list[str] = []
        checks = 1
        passed_checks = 0
        if page_count >= min_pages:
            passed_checks += 1
        else:
            failures.append(f"pages {page_count} < min_pages {min_pages}")

        if require_text or require_thai:
            checks += 1
            if full_text.strip():
                passed_checks += 1
            else:
                failures.append("PDF has no extractable text")

        if require_thai:
            checks += 1
            if _THAI_RE.search(full_text):
                passed_checks += 1
            else:
                failures.append("No Thai glyphs detected in PDF text")

        if no_tofu:
            checks += 1
            if not any(ch in full_text for ch in _TOFU_CHARS):
                passed_checks += 1
            else:
                failures.append("Missing/tofu replacement glyphs detected")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(passed_checks / checks, 4),
            notes=(
                f"{raw_path}: {page_count} page(s) verified"
                if passed
                else "; ".join(failures)
            ),
            details={"page_count": page_count, "text_chars": len(full_text)},
        )
