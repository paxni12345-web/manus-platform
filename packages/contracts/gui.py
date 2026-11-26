"""Contracts for E20 GUI agent sessions, actions, takeover triggers, and ports."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import TaskId, UtcDateTime, new_ulid, utc_now


class _StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GuiEnvKind(StrEnum):
    """Supported sandboxed GUI runtime environments."""

    linux_desktop = "linux_desktop"
    android = "android"
    windows_vm = "windows_vm"


class GuiSessionState(StrEnum):
    """Lifecycle states of an interactive GUI agent session."""

    starting = "starting"
    running = "running"
    awaiting_approval = "awaiting_approval"
    takeover_active = "takeover_active"
    completed = "completed"
    failed = "failed"
    stopped = "stopped"


class GuiActionKind(StrEnum):
    """Canonical GUI action types across desktop and mobile environments."""

    click = "click"
    double_click = "double_click"
    right_click = "right_click"
    type = "type"
    key = "key"
    scroll = "scroll"
    drag = "drag"
    wait = "wait"
    open_app = "open_app"
    screenshot = "screenshot"
    done = "done"


class GuiTakeoverTrigger(StrEnum):
    """Sensitive screen categories requiring mandatory human takeover (Rule #16)."""

    captcha = "captcha"
    otp = "otp"
    login = "login"
    payment = "payment"
    manual = "manual"


class GuiActionSpec(_StrictContract):
    """Contract-level action payload exchanged across tools and GUI executors."""

    kind: GuiActionKind
    x: int | None = Field(default=None, ge=0, le=7680)
    y: int | None = Field(default=None, ge=0, le=4320)
    to_x: int | None = Field(default=None, ge=0, le=7680)
    to_y: int | None = Field(default=None, ge=0, le=4320)
    text: str | None = Field(default=None, max_length=4096)
    keys: tuple[str, ...] = ()
    target_ref: str | None = Field(default=None, max_length=128)
    direction: str | None = Field(default=None, max_length=16)
    amount: int = Field(default=0, ge=0, le=10000)


class GuiActionOutcome(_StrictContract):
    """Deterministic result of executing a single GUI action."""

    ok: bool
    error: str | None = Field(default=None, max_length=512)
    takeover_required: GuiTakeoverTrigger | None = None
    screen_changed: bool = True
    masked: bool = True
    ocr_text: str = Field(default="", max_length=16384)
    screenshot_ref: str | None = Field(default=None, max_length=512)


class GuiStepRecord(_StrictContract):
    """Recorded GUI session step with masked screenshot reference only."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    step_index: int = Field(ge=0)
    action: GuiActionSpec
    ok: bool = True
    masked_screenshot_key: str | None = Field(default=None, max_length=512)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class GuiRecordingPolicy(_StrictContract):
    """Consent and retention configuration for GUI screenshots and video."""

    consent_granted: bool = False
    retention_days: int = Field(default=7, ge=0, le=365)
    mask_sensitive_regions: bool = True


class GuiSession(_StrictContract):
    """GUI runtime session attached to an agent task."""

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    task_id: TaskId
    env_kind: GuiEnvKind = GuiEnvKind.linux_desktop
    state: GuiSessionState = GuiSessionState.starting
    started_at: UtcDateTime = Field(default_factory=utc_now)
    ended_at: UtcDateTime | None = None
    recording_key: str | None = Field(default=None, max_length=512)
    takeover_reason: GuiTakeoverTrigger | None = None


@runtime_checkable
class GuiToolExecutorPort(Protocol):
    """Port implemented by GUI runtime backends for tools/gui without coupling."""

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        """Execute one bounded GUI action in a sandboxed session."""

    async def find_element(self, session_id: str, description: str) -> str | None:
        """Locate a UI target ref via a11y, OCR, or vision grounding."""

    async def read_screen(self, session_id: str) -> str:
        """Return redacted OCR and accessibility text from the active screen."""


__all__ = [
    "GuiActionKind",
    "GuiActionOutcome",
    "GuiActionSpec",
    "GuiEnvKind",
    "GuiRecordingPolicy",
    "GuiSession",
    "GuiSessionState",
    "GuiStepRecord",
    "GuiTakeoverTrigger",
    "GuiToolExecutorPort",
]
