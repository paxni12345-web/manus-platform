"""AI identity disclosure compliance for all inbound and outbound telephony calls."""

from __future__ import annotations

from packages.contracts.realtime import CallRecord


class AiCallDisclosurePolicy:
    """Enforces Rule #17: every telephony call must announce AI identity."""

    def build_disclosure_script(
        self, agent_name: str = "Manus", lang: str = "th"
    ) -> str:
        """Return localized mandatory AI disclosure greeting."""
        if lang.lower().startswith("th"):
            return f"สวัสดีครับ ดิฉัน/ผมคือผู้ช่วย AI ของ {agent_name} ครับ"
        return f"Hello, I am an AI assistant calling on behalf of {agent_name}."

    def mark_announced(self, record: CallRecord) -> CallRecord:
        """Return CallRecord with ai_announced=True."""
        return record.model_copy(update={"ai_announced": True})

    def ensure_disclosed(self, record: CallRecord) -> None:
        """Raise PermissionError if CallRecord has not announced AI identity."""
        if not record.ai_announced:
            raise PermissionError(
                "Compliance violation: AI disclosure is required on every call"
            )
