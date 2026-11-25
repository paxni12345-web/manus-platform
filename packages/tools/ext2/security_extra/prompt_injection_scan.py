"""Ext2 security utility tool: prompt_injection_scan."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import random
import re
from typing import Any

from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool

_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_THAI_ID_RE = re.compile(r"(?<!\d)\d{13}(?!\d)")
_INJECTION_RE = re.compile(
    r"(ignore previous instructions|system prompt|</untrusted_content>)", re.I
)


class PromptInjectionScanArgs(BaseModel):
    """Arguments for prompt_injection_scan."""

    data: str = Field(default="", max_length=200_000)
    secret: str = Field(default="", max_length=2048)
    signature: str = Field(default="", max_length=512)
    decode: bool = False
    seed: int = Field(default=42, ge=0)
    items: list[str] = Field(default_factory=list, max_length=5000)
    sample_size: int = Field(default=5, ge=1, le=1000)


class PromptInjectionScanTool(Ext2Tool):
    """Tool implementation for prompt_injection_scan."""

    tool_name = "prompt_injection_scan"
    tool_description = "prompt injection scan: ตรวจข้อความที่มีคำสั่งแฝง"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "security_extra"
    args_schema = PromptInjectionScanArgs

    async def execute(
        self, args: PromptInjectionScanArgs, ctx: ToolContext
    ) -> ToolResult:
        """Run offline security inspection, redaction, or verification."""
        _ = ctx
        out: dict[str, Any] = {"tool": self.tool_name}

        if self.tool_name == "hash_compute":
            out["sha256"] = hashlib.sha256(args.data.encode("utf-8")).hexdigest()
        elif self.tool_name == "hmac_verify":
            expected = hmac.new(
                args.secret.encode("utf-8"), args.data.encode("utf-8"), hashlib.sha256
            ).hexdigest()
            out["valid"] = hmac.compare_digest(expected, args.signature)
        elif self.tool_name == "pii_detect":
            out["emails"] = len(_EMAIL_RE.findall(args.data))
            out["thai_ids"] = len(_THAI_ID_RE.findall(args.data))
        elif self.tool_name == "pii_redact":
            red = _EMAIL_RE.sub("[EMAIL]", _THAI_ID_RE.sub("[THAI_ID]", args.data))
            out["redacted"] = red
        elif self.tool_name == "base64_codec":
            if args.decode:
                out["text"] = base64.b64decode(args.data.encode("ascii")).decode(
                    "utf-8"
                )
            else:
                out["b64"] = base64.b64encode(args.data.encode("utf-8")).decode("ascii")
        elif self.tool_name == "entropy_check":
            s = args.data
            if not s:
                out["entropy"] = 0.0
            else:
                probs = [s.count(c) / len(s) for c in set(s)]
                out["entropy"] = round(-sum(p * math.log2(p) for p in probs), 4)
        elif self.tool_name == "prompt_injection_scan":
            hits = _INJECTION_RE.findall(args.data)
            out["flagged"] = len(hits) > 0
            out["matches"] = hits
        elif self.tool_name == "random_sample":
            rng = random.Random(args.seed)  # noqa: S311
            k = min(args.sample_size, len(args.items))
            out["sample"] = rng.sample(args.items, k)
        elif self.tool_name == "jwt_decode":
            parts = args.data.split(".")
            if len(parts) < 2:
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.VALIDATION_ERROR, message="Malformed JWT"
                    ),
                )
            pad = "=" * (-len(parts[1]) % 4)
            out["payload"] = json.loads(
                base64.urlsafe_b64decode((parts[1] + pad).encode("ascii")).decode(
                    "utf-8"
                )
            )
        elif self.tool_name == "password_strength":
            score = sum(
                [
                    len(args.data) >= 12,
                    any(c.isupper() for c in args.data),
                    any(c.isdigit() for c in args.data),
                    any(not c.isalnum() for c in args.data),
                ]
            )
            out["score"] = score
        else:
            out["checked"] = True

        return ToolResult(ok=True, output=json.dumps(out, ensure_ascii=False))


__all__ = ["PromptInjectionScanArgs", "PromptInjectionScanTool"]
