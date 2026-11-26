"""Unit tests for GuiService lifecycle and env destruction on task end."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from packages.contracts.common import new_task_id
from packages.contracts.gui import (
    GuiActionKind,
    GuiActionSpec,
    GuiEnvKind,
    GuiSessionState,
    GuiTakeoverTrigger,
)
from packages.gui_agent.env.linux_desktop import LinuxDesktopEnvironment
from packages.gui_agent.env.pool import WarmEnvPool
from packages.gui_agent.events import GuiEvent
from packages.gui_agent.service import GuiService


class _StubRunner:
    async def run(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> tuple[int, bytes, bytes]:
        if argv and argv[0] == "import":
            return (0, b"PNG", b"")
        return (0, b"", b"")


async def test_service_destroys_env_on_task_end_and_streams_events() -> None:
    pool = WarmEnvPool(
        factory=lambda kind: LinuxDesktopEnvironment(runner=_StubRunner())
    )
    events: list[GuiEvent] = []
    service = GuiService(env_pool=pool, event_sink=events.append)

    session = await service.start_session(
        user_id="user-1",
        task_id=new_task_id(),
        env_kind=GuiEnvKind.linux_desktop,
    )
    env = service.get_active_env(session.id)
    assert env is not None
    assert bool(env.is_running) is True

    ok_outcome = await service.execute_action(
        session.id,
        GuiActionSpec(kind=GuiActionKind.click, x=15, y=25),
        ocr_text="Dashboard ready",
    )
    assert ok_outcome.ok is True
    assert len(events) == 3

    takeover_outcome = await service.execute_action(
        session.id,
        GuiActionSpec(kind=GuiActionKind.type, text="secret"),
        ocr_text="Please enter your password to Sign in",
    )
    assert takeover_outcome.ok is False
    assert takeover_outcome.takeover_required == GuiTakeoverTrigger.login

    closed = await service.end_session(session.id, destroy_env=True)
    assert closed.state == GuiSessionState.completed
    assert bool(env.is_running) is False
    assert service.get_active_env(session.id) is None
