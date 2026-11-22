"""Deterministic fault injection for synthetic fakesite servers.

Callers: evals/fakesites/framework.py and E31 site unit tests.
Constraints: Uses seeded PRNG only; deterministic under identical seed and index.
"""

from __future__ import annotations

import random

from pydantic import BaseModel, ConfigDict, Field


class FaultConfig(BaseModel):
    """Configurable fault behaviors injected deterministically by fakesites."""

    model_config = ConfigDict(frozen=True)

    seed: int = 42
    slow_delay_ms: int = Field(default=0, ge=0, le=30000)
    random_500_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    mutate_dom: bool = False
    cookie_banner: bool = False


class FaultInjector:
    """Evaluates per-request faults deterministically given FaultConfig + request id."""

    def __init__(self, config: FaultConfig | None = None) -> None:
        self._config = config or FaultConfig()

    @property
    def config(self) -> FaultConfig:
        """Return active fault configuration."""
        return self._config

    def should_fail_500(self, request_index: int, path: str) -> bool:
        """Return True deterministically if this request injects HTTP 500."""
        if self._config.random_500_rate <= 0.0:
            return False
        rng = random.Random(f"{self._config.seed}:{request_index}:{path}")  # noqa: S311
        return rng.random() < self._config.random_500_rate

    def apply_dom_traits(self, html: str, *, suffix: str = "v2") -> str:
        """Optionally inject cookie banner or randomized DOM id suffix."""
        out = html
        if self._config.mutate_dom:
            out = out.replace('data-dom-id="', f'data-dom-id="{suffix}-')
        if self._config.cookie_banner:
            banner = (
                '<div id="fake-cookie-banner" role="dialog">'
                "ยอมรับคุกกี้จำลอง <button type='button'>Accept Mock Cookies</button></div>"
            )
            if "</body>" in out:
                out = out.replace("</body>", f"{banner}</body>", 1)
            else:
                out = f"{banner}{out}"
        return out


__all__ = ["FaultConfig", "FaultInjector"]
