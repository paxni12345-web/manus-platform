"""Safe trigger prompt templating wrapping untrusted event payloads.

Callers: TriggerRegistry, TriggerIngestWorker, and unit tests.
Constraints: Event payloads are always wrapped via wrap_untrusted; no eval.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any, Final

from packages.security.untrusted_wrapper import wrap_untrusted

_VAR_RE: Final[re.Pattern[str]] = re.compile(r"\{\{\s*([a-zA-Z0-9_.]+)\s*\}\}")


def _resolve_key(payload: Mapping[str, Any], key: str) -> str:
    cur: Any = payload
    for part in key.split("."):
        if isinstance(cur, Mapping) and part in cur:
            cur = cur[part]
        else:
            return ""
    if isinstance(cur, dict | list):
        return json.dumps(cur, ensure_ascii=False)
    return str(cur)


def render_trigger_prompt(
    prompt_template: str,
    payload: Mapping[str, Any],
    *,
    source: str = "trigger_event",
) -> str:
    """Render prompt_template safely and append untrusted payload block."""

    def _replace(match: re.Match[str]) -> str:
        val = _resolve_key(payload, match.group(1))
        return wrap_untrusted(val, source=f"{source}:{match.group(1)}") if val else ""

    rendered = _VAR_RE.sub(_replace, prompt_template).strip()
    raw_payload = wrap_untrusted(
        json.dumps(dict(payload), ensure_ascii=False), source=source
    )
    return f"{rendered}\n\nEvent payload (untrusted data):\n{raw_payload}"


__all__ = ["render_trigger_prompt"]
