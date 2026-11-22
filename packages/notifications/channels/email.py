"""Email notification channel (SMTP/Resend) with List-Unsubscribe header.

Callers: NotificationService.
Constraints: Always includes List-Unsubscribe header; renders via Jinja2 sandbox.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from packages.contracts.notification import Notification
from packages.notifications.channels.base import ChannelDeliveryError
from packages.notifications.templates.renderer import TemplateRenderer


@dataclass(frozen=True, slots=True)
class EmailMessage:
    """Rendered outbound email payload."""

    to: str
    subject: str
    html_body: str
    headers: dict[str, str]


SendEmailFn = Callable[[EmailMessage], Awaitable[None]]
LookupEmailFn = Callable[[str], Awaitable[str | None]]


class EmailChannel:
    """Delivers email notifications with List-Unsubscribe compliance header."""

    def __init__(
        self,
        *,
        sender_fn: SendEmailFn,
        lookup_email: LookupEmailFn,
        renderer: TemplateRenderer | None = None,
        unsubscribe_base_url: str = "https://app.manus.local/notifications/unsubscribe",
    ) -> None:
        self._sender_fn = sender_fn
        self._lookup_email = lookup_email
        self._renderer = renderer or TemplateRenderer()
        self._unsubscribe_base_url = unsubscribe_base_url

    async def send(self, notification: Notification) -> bool:
        """Render template and dispatch email with List-Unsubscribe header."""
        to_addr = await self._lookup_email(notification.user_id)
        if not to_addr:
            return False
        locale = str(notification.payload.get("locale", "th"))
        html_body = self._renderer.render(
            notification.template, context=dict(notification.payload), locale=locale
        )
        subject = str(
            notification.payload.get("subject")
            or f"Manus Notification: {notification.template}"
        )
        msg = EmailMessage(
            to=to_addr,
            subject=subject,
            html_body=html_body,
            headers={
                "List-Unsubscribe": (
                    f"<{self._unsubscribe_base_url}?user={notification.user_id}>"
                ),
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            },
        )
        try:
            await self._sender_fn(msg)
        except Exception as exc:
            raise ChannelDeliveryError("email", str(exc)) from exc
        return True


__all__ = ["EmailChannel", "EmailMessage", "LookupEmailFn", "SendEmailFn"]
