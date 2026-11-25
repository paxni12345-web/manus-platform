"""Locust load-test scenarios for ext2: 500 rps webhooks, 100 voice, 20 GUI sessions.

Callers: Locust CLI (`locust -f tests/load/locustfile_ext2.py`).
Constraints: Graceful typed fallback when `locust` is not installed; <= 160 LOC.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

_F = TypeVar("_F", bound=Callable[..., Any])

if TYPE_CHECKING:

    class HttpUser:
        wait_time: Any
        client: Any

    def between(min_wait: float, max_wait: float) -> Any: ...
    def task(weight: int = 1) -> Callable[[_F], _F]: ...

else:
    try:
        from locust import HttpUser, between, task
    except ImportError:  # pragma: no cover - optional load dependency

        class HttpUser:
            """Lightweight fallback when locust is not installed in .venv."""

            wait_time: Any = None
            client: Any = None

        def between(min_wait: float, max_wait: float) -> tuple[float, float]:
            """Return wait bounds tuple when locust is absent."""
            return (min_wait, max_wait)

        def task(weight: int = 1) -> Callable[[_F], _F]:
            """No-op task decorator when locust is absent."""
            del weight

            def _wrap(fn: _F) -> _F:
                return fn

            return _wrap


def _sign_webhook(body: bytes, secret: str = "") -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


class ChannelWebhookUser(HttpUser):
    """Simulates 500 rps inbound channel webhook traffic."""

    wait_time = between(0.01, 0.05)

    @task(5)
    def post_line_webhook(self) -> None:
        """Send signed LINE OA webhook event."""
        payload = json.dumps(
            {
                "events": [
                    {
                        "type": "message",
                        "message": {
                            "type": "text",
                            "id": f"ev-{int(time.time() * 1000)}",
                            "text": "สถานะงาน",
                        },
                        "source": {"type": "user", "userId": "U-load-1"},
                    }
                ]
            }
        ).encode("utf-8")
        if self.client is not None:
            self.client.post(
                "/v1/channels/line_oa/webhook",
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "X-Line-Signature": _sign_webhook(payload),
                },
            )


class VoiceSessionUser(HttpUser):
    """Simulates 100 concurrent voice streaming sessions."""

    wait_time = between(0.2, 0.5)

    @task(2)
    def voice_turn_ping(self) -> None:
        """Send voice session heartbeat / audio chunk metadata."""
        if self.client is not None:
            self.client.post(
                "/v1/voice/sessions/ping",
                json={"session_id": "voice-load-1", "seq": 1},
            )


class GuiSessionUser(HttpUser):
    """Simulates 20 concurrent GUI / browser-use control sessions."""

    wait_time = between(0.5, 1.5)

    @task(1)
    def gui_action_step(self) -> None:
        """Submit a simulated GUI viewport action step."""
        if self.client is not None:
            self.client.post(
                "/v1/gui/sessions/step",
                json={"session_id": "gui-load-1", "action": "screenshot"},
            )


__all__ = [
    "ChannelWebhookUser",
    "GuiSessionUser",
    "VoiceSessionUser",
]
