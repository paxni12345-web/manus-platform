"""Grader validating OOXML PPTX slide count and slide title placeholders offline.

Callers: evals/runner.py and unit tests.
Constraints: Uses stdlib zipfile + ElementTree (no python-pptx required); zero network.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, resolve_workspace_path

_SLIDE_RE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _extract_slide_info(xml_bytes: bytes) -> tuple[bool, list[str]]:
    root = ET.fromstring(xml_bytes)  # noqa: S314
    texts = [el.text.strip() for el in root.iter() if _local(el.tag) == "t" and el.text]
    has_title = False
    for sp in root.iter():
        if _local(sp.tag) != "sp":
            continue
        is_title_ph = any(
            _local(el.tag) == "ph"
            and el.attrib.get("type", "title") in {"title", "ctrTitle"}
            for el in sp.iter()
        )
        if not is_title_ph:
            continue
        if any(
            _local(el.tag) == "t" and el.text and el.text.strip() for el in sp.iter()
        ):
            has_title = True
            break
    return has_title, [t for t in texts if t]


class PptxCheckGrader:
    """Verifies slide counts (`exact_slides`/`min_slides`) and slide titles."""

    grader_type = "pptx_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Inspect a workspace `.pptx` archive for slide count and title checks."""
        raw_path = str(params.get("path", "")).strip()
        if not raw_path:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing 'path' parameter",
            )
        pptx_path = resolve_workspace_path(ctx.workspace_dir, raw_path)
        if not pptx_path.is_file():
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"PPTX file not found: {raw_path}",
            )

        try:
            with zipfile.ZipFile(pptx_path, "r") as zf:
                numbered = [
                    (int(m.group(1)), name)
                    for name in zf.namelist()
                    if (m := _SLIDE_RE.match(name)) is not None
                ]
                numbered.sort(key=lambda pair: pair[0])
                slides = [_extract_slide_info(zf.read(name)) for _, name in numbered]
        except Exception as exc:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"Invalid PPTX archive: {exc}",
            )

        slide_count = len(slides)
        exact_slides = params.get("exact_slides")
        min_slides = int(params.get("min_slides", 1))
        require_titles = bool(params.get("require_titles", False))

        failures: list[str] = []
        checks = 1
        passed_checks = 0
        if exact_slides is not None:
            if slide_count == int(exact_slides):
                passed_checks += 1
            else:
                failures.append(
                    f"slide_count {slide_count} != exact_slides {int(exact_slides)}"
                )
        elif slide_count >= min_slides:
            passed_checks += 1
        else:
            failures.append(f"slide_count {slide_count} < min_slides {min_slides}")

        titled_count = sum(1 for has_title, _ in slides if has_title)
        if require_titles:
            checks += 1
            if slide_count > 0 and titled_count == slide_count:
                passed_checks += 1
            else:
                failures.append(f"only {titled_count}/{slide_count} slides have titles")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(passed_checks / checks, 4),
            notes=(
                f"{raw_path}: {slide_count} slide(s) verified"
                if passed
                else "; ".join(failures)
            ),
            details={"slide_count": slide_count, "titled_slides": titled_count},
        )
