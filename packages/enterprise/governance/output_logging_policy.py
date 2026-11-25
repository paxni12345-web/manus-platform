"""Output and prompt logging policy with zero-content-retention mode."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field


class OutputLoggingPolicy(BaseModel):
    """Controls whether prompt/output bodies are logged and for how long."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    log_prompts: bool = False
    log_outputs: bool = False
    retention_days: int = Field(default=30, ge=0)


class LoggedExecutionRecord(BaseModel):
    """Execution audit record respecting OutputLoggingPolicy."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: str
    org_id: str
    model_id: str
    prompt_text: str | None = None
    output_text: str | None = None
    content_logged: bool
    retention_days: int
    expires_at: datetime | None = None


class OutputLoggingController:
    """Constructs execution log records that omit content when disabled."""

    def build_log_record(
        self,
        policy: OutputLoggingPolicy,
        request_id: str,
        model_id: str,
        *,
        prompt_text: str,
        output_text: str,
        now: datetime | None = None,
    ) -> LoggedExecutionRecord:
        """Build a log record storing prompt/output only if explicitly enabled."""
        ts = now or datetime.now(UTC)
        stored_prompt = prompt_text if policy.log_prompts else None
        stored_output = output_text if policy.log_outputs else None
        content_logged = policy.log_prompts or policy.log_outputs
        expires_at = (
            ts + timedelta(days=policy.retention_days)
            if content_logged and policy.retention_days > 0
            else None
        )
        return LoggedExecutionRecord(
            request_id=request_id,
            org_id=policy.org_id,
            model_id=model_id,
            prompt_text=stored_prompt,
            output_text=stored_output,
            content_logged=content_logged,
            retention_days=policy.retention_days,
            expires_at=expires_at,
        )
