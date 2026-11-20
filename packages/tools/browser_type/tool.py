"""Browser type tool with secret scrubbing and editable-element validation.

Callers: Agent tool runner and built-in tool catalog (`packages/tools/catalog.py`).
Constraints: Blocks typing secrets via `secret_scrubber` and wraps output as untrusted.
"""

from __future__ import annotations

from typing import Any, Final, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.secret_scrubber import scrub_secrets
from packages.security.untrusted_wrapper import escape_untrusted_tags, wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import PolicyDenied, ToolArgumentError
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserTypeArgs

TYPABLE_TAGS: Final[frozenset[str]] = frozenset({"input", "textarea", "select"})
TYPABLE_ROLES: Final[frozenset[str]] = frozenset(
    {"textbox", "searchbox", "combobox", "spinbutton"}
)


class BrowserTypeTool(Tool):
    """Type text into an editable browser element after checking for secret leakage."""

    args_model = BrowserTypeArgs
    args_schema = BrowserTypeArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    def _ensure_no_secrets(self, text: str, ctx: ToolContext) -> None:
        raw_extra = ctx.extra.get("known_secrets", ())
        extra_secrets = (
            tuple(str(item) for item in raw_extra if item)
            if isinstance(raw_extra, (list, tuple, set, frozenset))
            else ()
        )
        scrubbed = scrub_secrets(text, extra_secrets=extra_secrets)
        if scrubbed != text:
            raise PolicyDenied(
                "Refusing to type secret or credential material into browser element.",
                policy="secret_scrubber",
                hint="Do not type API keys, tokens, or secrets into web inputs.",
            )

    async def run(
        self,
        args: BrowserTypeArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserTypeArgs)
            else cast(BrowserTypeArgs, self.validate_args(args))
        )

        self._ensure_no_secrets(parsed.text, ctx)

        snapshot = ctx.extra.get("browser_snapshot")
        selector: str | None = None
        if isinstance(snapshot, dict):
            if bool(snapshot.get("stale")):
                raise ToolArgumentError(
                    "Browser DOM snapshot is stale; run browser_view before typing.",
                    field="index",
                    code=ErrorCode.INVALID_TRANSITION,
                )
            snap_elements = snapshot.get("elements")
            if isinstance(snap_elements, list):
                if parsed.index >= len(snap_elements):
                    msg = (
                        f"Element index {parsed.index} is out of range "
                        f"(available: {len(snap_elements)})."
                    )
                    raise ToolArgumentError(msg, field="index")
                target = snap_elements[parsed.index]
                if isinstance(target, dict):
                    tag = str(target.get("tag") or "").lower()
                    role = str(target.get("role") or "").lower()
                    editable = bool(target.get("contenteditable"))
                    if (
                        tag
                        and tag not in TYPABLE_TAGS
                        and role not in TYPABLE_ROLES
                        and not editable
                    ):
                        msg = (
                            f"Element at index {parsed.index} (<{tag}>) "
                            "is not a typable input element."
                        )
                        raise ToolArgumentError(msg, field="index")
                    if target.get("selector"):
                        selector = str(target["selector"])

        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "type",
            {
                "action": "type",
                "index": parsed.index,
                "selector": selector,
                "text": parsed.text,
                "clear": parsed.clear,
                "submit": parsed.submit,
            },
        )

        url = str(raw.get("url") or "about:blank")
        title = str(raw.get("title") or "")
        safe_title = escape_untrusted_tags(title)
        summary = (
            f"Typed {len(parsed.text)} chars into element [{parsed.index}] "
            f"(clear={parsed.clear}, submit={parsed.submit}). URL: {url}"
        )
        wrapped = wrap_untrusted(summary, source=url)

        return ToolResult(
            ok=True,
            output={
                "url": url,
                "title": safe_title,
                "index": parsed.index,
                "clear": parsed.clear,
                "submit": parsed.submit,
                "typed_length": len(parsed.text),
                "content": wrapped,
            },
        )


TOOL = BrowserTypeTool()


def build_tool() -> BrowserTypeTool:
    """Construct the default BrowserTypeTool instance."""
    return BrowserTypeTool()


__all__ = ["TOOL", "TYPABLE_ROLES", "TYPABLE_TAGS", "BrowserTypeTool", "build_tool"]
