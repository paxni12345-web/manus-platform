"""In-process fake SMTP server/sink for offline email delivery tests."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SmtpMessage:
    """Captured outbound SMTP message."""

    mail_from: str
    rcpt_to: list[str]
    subject: str
    body: str


@dataclass
class FakeSmtpServer:
    """Offline SMTP sink recording sent messages without network I/O."""

    outbox: list[SmtpMessage] = field(default_factory=list)
    fail_next: bool = False

    def send_mail(
        self,
        mail_from: str,
        rcpt_to: list[str],
        subject: str,
        body: str,
    ) -> dict[str, str]:
        """Record an outbound email or raise RuntimeError when fail_next is set."""
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("SMTP 451 temporary failure")
        msg = SmtpMessage(
            mail_from=mail_from,
            rcpt_to=list(rcpt_to),
            subject=subject,
            body=body,
        )
        self.outbox.append(msg)
        return {"status": "queued", "id": f"smtp-{len(self.outbox)}"}

    def clear(self) -> None:
        """Clear all recorded messages."""
        self.outbox.clear()
