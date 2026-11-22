"""Long task ledger: concise executive view of goal, progress, findings, and cost."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field


class LongTaskLedger(BaseModel):
    """Structured ledger readable by a human or agent in under 1 minute."""

    task_id: str = Field(min_length=1)
    goal: str = Field(min_length=1)
    completed_steps: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    tokens_spent: int = Field(default=0, ge=0)
    cost_usd: Decimal = Field(default=Decimal("0"))

    def record_step(self, step_summary: str, *, tokens: int = 0) -> None:
        """Record a completed step and accumulate tokens."""
        self.completed_steps.append(step_summary)
        if tokens > 0:
            self.tokens_spent += tokens

    def add_finding(self, finding: str) -> None:
        """Record a key finding."""
        if finding not in self.findings:
            self.findings.append(finding)

    def add_question(self, question: str) -> None:
        """Record an open question or blocker."""
        if question not in self.open_questions:
            self.open_questions.append(question)

    def render_summary(self, *, max_recent_steps: int = 10) -> str:
        """Render a compact, scannable ledger summary."""
        lines = [
            f"# Task Ledger: {self.task_id}",
            f"Goal: {self.goal}",
            f"Progress: {len(self.completed_steps)} step(s) | "
            f"Tokens: {self.tokens_spent} | Cost: ${self.cost_usd}",
        ]
        if self.completed_steps:
            lines.append("Recent Completed:")
            for step in self.completed_steps[-max_recent_steps:]:
                lines.append(f"- {step}")
        if self.findings:
            lines.append("Key Findings:")
            for f in self.findings:
                lines.append(f"- {f}")
        if self.open_questions:
            lines.append("Open Questions:")
            for q in self.open_questions:
                lines.append(f"- {q}")
        return "\n".join(lines)
