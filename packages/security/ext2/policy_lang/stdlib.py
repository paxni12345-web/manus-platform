"""Standard-library predicates for policy DSL evaluation."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.security_ext2 import TaintSource
from packages.security.ext2.taint.labels import UNTRUSTED_SOURCES


class EvalContext(BaseModel):
    """Pure input context passed to policy evaluation."""

    model_config = ConfigDict(frozen=True)

    tool: str
    role: str = "user"
    args: dict[str, Any] = Field(default_factory=dict)
    taint_sources: tuple[TaintSource, ...] = ()
    hour: int = Field(default=12, ge=0, le=23)
    domain: str = ""
    amount: float = 0.0


def _extract_domain(ctx: EvalContext) -> str:
    if ctx.domain:
        return ctx.domain.strip().lower()
    raw_domain = ctx.args.get("domain")
    if isinstance(raw_domain, str) and raw_domain.strip():
        return raw_domain.strip().lower()
    raw_url = ctx.args.get("url")
    if isinstance(raw_url, str) and raw_url.strip():
        host = urlsplit(raw_url).hostname or ""
        return host.lower()
    raw_to = ctx.args.get("to")
    if isinstance(raw_to, str) and "@" in raw_to:
        return raw_to.rsplit("@", 1)[1].strip().lower()
    return ""


def fn_domain_in(ctx: EvalContext, *domains: Any) -> bool:
    """Return True if the request domain matches any allowed domain or suffix."""
    actual = _extract_domain(ctx)
    if not actual:
        return False
    for d in domains:
        target = str(d).strip().lower()
        if actual == target or actual.endswith(f".{target}"):
            return True
    return False


def fn_amount_over(ctx: EvalContext, threshold: Any) -> bool:
    """Return True if the transaction amount exceeds threshold."""
    val = ctx.amount
    if val == 0.0 and "amount" in ctx.args:
        try:
            val = float(ctx.args["amount"])
        except (TypeError, ValueError):
            val = 0.0
    return val > float(threshold)


def fn_time_between(ctx: EvalContext, start_hour: Any, end_hour: Any) -> bool:
    """Return True if ctx.hour falls within [start_hour, end_hour] (wrap-safe)."""
    start = int(start_hour) % 24
    end = int(end_hour) % 24
    if start <= end:
        return start <= ctx.hour <= end
    return ctx.hour >= start or ctx.hour <= end


def fn_role_is(ctx: EvalContext, role: Any) -> bool:
    """Return True if ctx.role matches role (case-insensitive)."""
    return ctx.role.strip().lower() == str(role).strip().lower()


def fn_tainted(ctx: EvalContext, *sources: Any) -> bool:
    """Return True if context carries untrusted/secret taint."""
    if not sources:
        return any(
            s in UNTRUSTED_SOURCES or s == TaintSource.secret for s in ctx.taint_sources
        )
    wanted = {str(s).strip().lower() for s in sources}
    return any(s.value.lower() in wanted for s in ctx.taint_sources)


StdlibFn = Callable[..., bool]

STDLIB_FUNCTIONS: Final[dict[str, StdlibFn]] = {
    "domain_in": fn_domain_in,
    "amount_over": fn_amount_over,
    "time_between": fn_time_between,
    "role_is": fn_role_is,
    "tainted": fn_tainted,
}
