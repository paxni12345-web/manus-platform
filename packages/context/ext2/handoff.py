"""Handoff packet: complete state transfer across agent, subagent, or session."""

from __future__ import annotations

from pydantic import BaseModel, Field


class HandoffPacket(BaseModel):
    """Self-contained handoff summary so a receiver can continue without re-asking."""

    from_agent: str = Field(min_length=1)
    to_agent: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    constraints: list[str] = Field(default_factory=list)
    completed_work: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(min_length=1)
    artifacts: list[str] = Field(default_factory=list)
    open_risks: list[str] = Field(default_factory=list)

    def render(self) -> str:
        """Render the handoff packet as structured markdown."""
        lines = [
            f"## Handoff: {self.from_agent} -> {self.to_agent}",
            f"Goal: {self.goal}",
        ]
        if self.constraints:
            lines.append("Constraints: " + "; ".join(self.constraints))
        if self.completed_work:
            lines.append("Completed:")
            lines.extend(f"- {w}" for w in self.completed_work)
        lines.append("Next Actions:")
        lines.extend(f"- {a}" for a in self.next_actions)
        if self.artifacts:
            lines.append("Artifacts: " + ", ".join(self.artifacts))
        if self.open_risks:
            lines.append("Open Risks: " + "; ".join(self.open_risks))
        return "\n".join(lines)


class HandoffBuilder:
    """Validates and builds HandoffPacket instances."""

    def build(
        self,
        *,
        from_agent: str,
        to_agent: str,
        goal: str,
        next_actions: list[str],
        constraints: list[str] | None = None,
        completed_work: list[str] | None = None,
        artifacts: list[str] | None = None,
        open_risks: list[str] | None = None,
    ) -> HandoffPacket:
        """Create a validated HandoffPacket."""
        return HandoffPacket(
            from_agent=from_agent,
            to_agent=to_agent,
            goal=goal,
            constraints=list(constraints or []),
            completed_work=list(completed_work or []),
            next_actions=next_actions,
            artifacts=list(artifacts or []),
            open_risks=list(open_risks or []),
        )
