"""Grader checking `.docx` structure: headings, TOC, tables, and image alt text.

Callers: evals/runner.py and unit tests.
Constraints: Uses python-docx; <150 LOC; zero network calls.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, resolve_workspace_path


class DocxCheckGrader:
    """Validates `.docx` heading count, TOC presence, table count, and alt text."""

    grader_type = "docx_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Inspect a `.docx` file in the task workspace."""
        raw_path = str(params.get("path", "")).strip()
        if not raw_path:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing required param 'path'",
            )
        resolved = resolve_workspace_path(ctx.workspace_dir, raw_path)
        if not resolved.is_file():
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"File not found: {raw_path}",
            )

        docx = importlib.import_module("docx")
        doc = docx.Document(str(resolved))

        headings = [
            p.text.strip()
            for p in doc.paragraphs
            if p.style and p.style.name.lower().startswith("heading") and p.text.strip()
        ]
        all_text = "\n".join(p.text for p in doc.paragraphs)
        has_toc = (
            "TOC" in doc.element.xml
            or "table of contents" in all_text.lower()
            or "สารบัญ" in all_text
        )
        tables_count = len(doc.tables)

        failures: list[str] = []
        checks = 0
        passed_checks = 0

        if bool(params.get("require_toc", False)):
            checks += 1
            if has_toc:
                passed_checks += 1
            else:
                failures.append("missing table of contents")

        if params.get("min_headings") is not None:
            checks += 1
            req_h = int(params["min_headings"])
            if len(headings) >= req_h:
                passed_checks += 1
            else:
                failures.append(f"headings {len(headings)} < {req_h}")

        if params.get("min_tables") is not None:
            checks += 1
            req_t = int(params["min_tables"])
            if tables_count >= req_t:
                passed_checks += 1
            else:
                failures.append(f"tables {tables_count} < {req_t}")

        if bool(params.get("require_alt_text", False)):
            checks += 1
            xml = doc.element.xml
            has_drawing = "<w:drawing" in xml or "<wp:docPr" in xml
            if not has_drawing or 'descr="' in xml:
                passed_checks += 1
            else:
                failures.append("embedded image missing alt text (descr)")

        if checks == 0:
            checks = 1
            if headings or all_text.strip():
                passed_checks = 1
            else:
                failures.append("empty docx document")

        passed = not failures
        score = round(passed_checks / checks, 4)
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=score,
            notes="docx check passed" if passed else "; ".join(failures),
            details={
                "headings": len(headings),
                "tables": tables_count,
                "has_toc": has_toc,
                "failures": failures,
            },
        )
