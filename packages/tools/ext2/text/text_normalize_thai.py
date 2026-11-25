"""Ext2 text tool: text_normalize_thai."""

from __future__ import annotations

import csv
import difflib
import html
import io
import json
import re
import unicodedata
from typing import Any

import yaml
from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.limits import enforce_input_limit
from packages.tools.ext2.output_utils import truncate_output
from packages.tools.ext2.untrusted import wrap_untrusted

_SAFE_KEY_RE = re.compile(r"\{\{([a-zA-Z0-9_.-]+)\}\}")


class TextNormalizeThaiArgs(BaseModel):
    """Arguments for text_normalize_thai."""

    text: str = Field(default="", max_length=200_000)
    secondary_text: str = Field(default="", max_length=200_000)
    pattern: str = Field(default="", max_length=1000)
    variables: dict[str, Any] = Field(default_factory=dict)
    chunk_size: int = Field(default=500, ge=16, le=20_000)
    wrap_as_untrusted: bool = False


class TextNormalizeThaiTool(Ext2Tool):
    """Tool implementation for text_normalize_thai."""

    tool_name = "text_normalize_thai"
    tool_description = (
        "text normalize thai: ทำข้อความไทยให้เป็นมาตรฐาน (สระ/วรรณยุกต์ซ้ำ, ZWSP)"
    )
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "text"
    args_schema = TextNormalizeThaiArgs

    async def execute(
        self, args: TextNormalizeThaiArgs, ctx: ToolContext
    ) -> ToolResult:
        """Run deterministic text processing for text_normalize_thai."""
        _ = ctx
        enforce_input_limit(args.text, "general")
        result_data: Any
        text = args.text

        if self.tool_name == "regex_extract":
            if not args.pattern:
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.VALIDATION_ERROR, message="pattern is required"
                    ),
                )
            compiled = re.compile(args.pattern)
            result_data = [
                m.groupdict() or m.groups() or m.group(0)
                for m in compiled.finditer(text)
            ]
        elif self.tool_name == "text_normalize_thai":
            cleaned = re.sub(
                r"[\u200b\u200c\u200d\ufeff]", "", unicodedata.normalize("NFC", text)
            )
            result_data = re.sub(r"([\u0e48-\u0e4c])\1+", r"\1", cleaned)
        elif self.tool_name == "thai_word_segment":
            result_data = re.findall(r"[\u0e00-\u0e7f]+|[a-zA-Z0-9]+|[^\s]", text)
        elif self.tool_name == "markdown_to_html":
            escaped = html.escape(text)
            escaped = re.sub(r"^#\s+(.+)$", r"<h1>\1</h1>", escaped, flags=re.M)
            result_data = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
        elif self.tool_name == "html_to_markdown":
            stripped = re.sub(
                r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.I | re.S
            )
            result_data = html.unescape(re.sub(r"<[^>]+>", " ", stripped)).strip()
        elif self.tool_name == "language_detect":
            thai_chars = len(re.findall(r"[\u0e00-\u0e7f]", text))
            latin_chars = len(re.findall(r"[a-zA-Z]", text))
            lang = (
                "th"
                if thai_chars > latin_chars
                else ("en" if latin_chars > 0 else "unknown")
            )
            result_data = {
                "language": lang,
                "thai_chars": thai_chars,
                "latin_chars": latin_chars,
            }
        elif self.tool_name == "text_chunker":
            size = args.chunk_size
            result_data = (
                [text[i : i + size] for i in range(0, len(text), size)] if text else []
            )
        elif self.tool_name == "token_estimate":
            thai = len(re.findall(r"[\u0e00-\u0e7f]", text))
            other = max(0, len(text) - thai)
            result_data = {
                "estimated_tokens": max(1, (thai // 2) + (other // 4)) if text else 0
            }
        elif self.tool_name == "similarity_score":
            a = set(text.lower().split())
            b = set(args.secondary_text.lower().split())
            score = len(a & b) / len(a | b) if (a or b) else 1.0
            result_data = {"jaccard": round(score, 6)}
        elif self.tool_name == "keyword_extract":
            words = [
                w.lower() for w in re.findall(r"[\u0e00-\u0e7fa-zA-Z0-9]{2,}", text)
            ]
            freq: dict[str, int] = {}
            for w in words:
                freq[w] = freq.get(w, 0) + 1
            result_data = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:15]
        elif self.tool_name == "readability_score":
            sentences = max(1, len(re.split(r"[.!?\n]+", text.strip())))
            words = re.findall(r"\S+", text)
            avg = len(words) / sentences
            result_data = {
                "words": len(words),
                "sentences": sentences,
                "avg_words_per_sentence": round(avg, 2),
            }
        elif self.tool_name == "slugify":
            norm = unicodedata.normalize("NFKC", text).strip().lower()
            result_data = re.sub(r"[^\u0e00-\u0e7fa-z0-9]+", "-", norm).strip("-")
        elif self.tool_name == "text_template_fill":
            result_data = _SAFE_KEY_RE.sub(
                lambda m: str(args.variables.get(m.group(1), m.group(0))), text
            )
        elif self.tool_name == "csv_to_markdown":
            rows = list(csv.reader(io.StringIO(text.strip())))
            if not rows:
                result_data = ""
            else:
                hdr = "| " + " | ".join(rows[0]) + " |"
                sep = "| " + " | ".join(["---"] * len(rows[0])) + " |"
                body = ["| " + " | ".join(r) + " |" for r in rows[1:]]
                result_data = "\n".join([hdr, sep, *body])
        elif self.tool_name == "json_diff":
            left = json.loads(text or "{}")
            right = json.loads(args.secondary_text or "{}")
            result_data = {
                "added": {k: right[k] for k in right if k not in left}
                if isinstance(left, dict) and isinstance(right, dict)
                else [],
                "removed": {k: left[k] for k in left if k not in right}
                if isinstance(left, dict) and isinstance(right, dict)
                else [],
                "changed": {
                    k: [left[k], right[k]]
                    for k in left
                    if isinstance(right, dict) and k in right and left[k] != right[k]
                }
                if isinstance(left, dict) and isinstance(right, dict)
                else [],
            }
        elif self.tool_name == "yaml_validate":
            parsed = yaml.safe_load(text)
            result_data = {"valid": parsed is not None, "type": type(parsed).__name__}
        elif self.tool_name == "jsonpath_query":
            doc: Any = json.loads(text or "{}")
            cur: Any = doc
            for part in [p for p in args.pattern.lstrip("$.").split(".") if p]:
                cur = (
                    cur.get(part)
                    if isinstance(cur, dict)
                    else (
                        cur[int(part)]
                        if isinstance(cur, list)
                        and part.isdigit()
                        and int(part) < len(cur)
                        else None
                    )
                )
            result_data = cur
        elif self.tool_name == "xml_to_json":
            if "<!ENTITY" in text.upper() or "<!DOCTYPE" in text.upper():
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.VALIDATION_ERROR,
                        message="DOCTYPE/ENTITY disallowed (XXE protection)",
                    ),
                )
            tags = re.findall(
                r"<([a-zA-Z0-9_:-]+)(?:[^>]*)>(.*?)</\1>", text, flags=re.S
            )
            result_data = [{"tag": t, "text": v.strip()} for t, v in tags]
        elif self.tool_name == "unicode_clean":
            result_data = "".join(
                ch
                for ch in text
                if ch in ("\n", "\t") or unicodedata.category(ch)[0] != "C"
            )
        else:
            result_data = "\n".join(
                difflib.unified_diff(
                    text.splitlines(), args.secondary_text.splitlines(), lineterm=""
                )
            )

        out_str = json.dumps({"result": result_data}, ensure_ascii=False)
        out_str = truncate_output(out_str, max_chars=8000).text
        if args.wrap_as_untrusted:
            out_str = wrap_untrusted(out_str, source="text_normalize_thai")
        return ToolResult(ok=True, output=out_str)


__all__ = ["TextNormalizeThaiArgs", "TextNormalizeThaiTool"]
