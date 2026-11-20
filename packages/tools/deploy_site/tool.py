"""Static site deployment tool with mandatory user approval and server-side upload.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Requires approval (risk=high); verifies index.html; secrets stay on server.
"""

from __future__ import annotations

import re
from typing import Protocol, runtime_checkable

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.deploy_site.schema import TOOL_SPEC, DeploySiteArgs
from packages.tools.errors import NeedsApproval, ToolExecutionError
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error

_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9-]+")


@runtime_checkable
class SiteDeployerPort(Protocol):
    """Server-side static hosting adapter keeping provider credentials off sandboxes."""

    async def deploy(
        self,
        *,
        task_id: str,
        directory: str,
        site_name: str,
        provider: str,
        index_html: str,
    ) -> str:
        """Upload static site assets from server and return public URL."""


def _normalize_slug(name: str | None, task_id: str) -> str:
    raw = (name or f"site-{task_id[-8:]}").strip().lower()
    cleaned = _SLUG_CLEAN_RE.sub("-", raw).strip("-")
    return cleaned or "manus-site"


async def _load_index_html(rel_dir: str, ctx: ToolContext) -> str | None:
    index_rel = "index.html" if rel_dir == "." else f"{rel_dir.rstrip('/')}/index.html"
    if ctx.workspace_path is not None:
        candidate = ctx.workspace_path / index_rel
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8", errors="replace")
        if ctx.sandbox is None:
            return None
    if ctx.sandbox is not None:
        sandbox = SandboxBinding.from_context(ctx)
        try:
            resp = await sandbox.read_file(index_rel, start_line=1, end_line=500)
            content = resp.get("content")
            if isinstance(content, str):
                return content
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return None
            raise
    return None


class DeploySiteTool(Tool):
    """Deploy a workspace static site directory after explicit user approval."""

    args_model = DeploySiteArgs
    args_schema = DeploySiteArgs

    def __init__(
        self,
        *,
        deployer: SiteDeployerPort | None = None,
        base_Pages_domain: str = "sites.manus.app",
    ) -> None:
        self._deployer = deployer
        self._domain = base_Pages_domain.strip().strip("/")

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for deploy_site."""
        return TOOL_SPEC

    async def run(self, args: DeploySiteArgs, ctx: ToolContext) -> ToolResult:
        """Enforce user approval, verify index.html exists, and deploy via server."""
        parsed = args if isinstance(args, DeploySiteArgs) else self.validate_args(args)
        provider = (parsed.provider or "cloudflare_pages").strip().lower()
        slug = _normalize_slug(parsed.name, str(ctx.task_id))

        if not bool(ctx.extra.get("approved")):
            raise NeedsApproval(
                f"Deploying directory {parsed.dir!r} to {provider} requires approval.",
                action=f"deploy_site:{parsed.dir}",
                risk=RiskLevel.high,
                details={"dir": parsed.dir, "name": slug, "provider": provider},
                hint="Approve the deployment request in the UI to publish the site.",
            )

        index_html = await _load_index_html(parsed.dir, ctx)
        if index_html is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=(
                        f"Static site directory {parsed.dir!r} does not contain "
                        "an index.html file."
                    ),
                    hint="Build or write index.html inside the target directory first.",
                    retryable=False,
                ),
            )

        deployer = self._deployer or ctx.extra.get("site_deployer")
        if isinstance(deployer, SiteDeployerPort):
            public_url = await deployer.deploy(
                task_id=str(ctx.task_id),
                directory=parsed.dir,
                site_name=slug,
                provider=provider,
                index_html=index_html,
            )
        else:
            if ctx.result_store is not None:
                key = f"sites/{ctx.task_id}/{slug}/index.html"
                await ctx.result_store.put_bytes(
                    key,
                    index_html.encode("utf-8"),
                    content_type="text/html; charset=utf-8",
                )
            public_url = f"https://{slug}.{self._domain}/"

        return ToolResult(
            ok=True,
            output={
                "url": public_url,
                "provider": provider,
                "site_name": slug,
                "dir": parsed.dir,
            },
        )


TOOL = DeploySiteTool()


def build_tool() -> DeploySiteTool:
    """Instantiate default DeploySiteTool for catalog discovery."""
    return DeploySiteTool()


__all__ = ["TOOL", "DeploySiteTool", "SiteDeployerPort", "build_tool"]
