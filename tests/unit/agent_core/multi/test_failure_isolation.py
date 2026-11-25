"""Unit tests for packages.agent_core.multi.failure_isolation."""

from __future__ import annotations

import asyncio

from packages.agent_core.multi.failure_isolation import FailureIsolator


async def test_killing_one_subagent_does_not_fail_team() -> None:
    """A cancelled/failing subagent is isolated so remaining agents finish."""
    isolator = FailureIsolator()

    async def doomed_agent() -> str:
        raise asyncio.CancelledError("killed")

    async def healthy_agent() -> str:
        return "ok"

    bad, good = await asyncio.gather(
        isolator.run_isolated(agent_id="ag_bad", fn=doomed_agent, max_retries=0),
        isolator.run_isolated(agent_id="ag_good", fn=healthy_agent, max_retries=0),
    )
    assert bad.succeeded is False
    assert good.succeeded is True
    assert good.value == "ok"
