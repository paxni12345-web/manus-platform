"""Canonical types for GUI observations, actions, and execution results."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.gui import (
    GuiActionKind,
    GuiActionSpec,
    GuiEnvKind,
    GuiTakeoverTrigger,
)


class ActionKind(StrEnum):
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


class Point(BaseModel):
    """2D screen coordinate bounded to 8K display limits."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    x: int = Field(ge=0, le=7680)
    y: int = Field(ge=0, le=4320)


class BoundingBox(BaseModel):
    """Axis-aligned UI element bounding box in screen pixels."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    x: int = Field(ge=0, le=7680)
    y: int = Field(ge=0, le=4320)
    width: int = Field(ge=0, le=7680)
    height: int = Field(ge=0, le=4320)

    @property
    def center(self) -> tuple[int, int]:
        """Return the integer center point of the bounding box."""
        return (self.x + self.width // 2, self.y + self.height // 2)

    @property
    def right(self) -> int:
        """Return the right edge x-coordinate."""
        return self.x + self.width

    @property
    def bottom(self) -> int:
        """Return the bottom edge y-coordinate."""
        return self.y + self.height


class WindowInfo(BaseModel):
    """Metadata describing an open GUI window."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    window_id: str = Field(min_length=1, max_length=128)
    title: str = Field(max_length=512)
    app_name: str = Field(default="", max_length=128)
    focused: bool = False
    bounds: BoundingBox | None = None


class A11yNode(BaseModel):
    """Normalized accessibility tree node with a step-stable reference ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ref: str = Field(min_length=1, max_length=128)
    role: str = Field(min_length=1, max_length=64)
    name: str = Field(default="", max_length=512)
    value: str = Field(default="", max_length=1024)
    bounds: BoundingBox | None = None
    focused: bool = False
    enabled: bool = True
    sensitive: bool = False
    children: tuple[A11yNode, ...] = ()


class OcrBlock(BaseModel):
    """OCR-extracted text block with bounding box and confidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(max_length=4096)
    bounds: BoundingBox
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    lang: str = Field(default="en", max_length=16)


class Observation(BaseModel):
    """Complete GUI observation captured from the sandboxed environment."""

    model_config = ConfigDict(
        extra="forbid",
        ser_json_bytes="base64",
        val_json_bytes="base64",
    )

    screenshot: bytes
    width: int = Field(default=1280, ge=1, le=7680)
    height: int = Field(default=720, ge=1, le=4320)
    a11y_tree: tuple[A11yNode, ...] | None = None
    ocr_blocks: tuple[OcrBlock, ...] | None = None
    cursor: Point | None = None
    window_list: tuple[WindowInfo, ...] = ()
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    env_kind: GuiEnvKind = GuiEnvKind.linux_desktop


class Action(BaseModel):
    """Canonical GUI action with coordinate and payload validation."""

    model_config = ConfigDict(extra="forbid")

    kind: ActionKind
    x: int | None = Field(default=None, ge=0, le=7680)
    y: int | None = Field(default=None, ge=0, le=4320)
    to_x: int | None = Field(default=None, ge=0, le=7680)
    to_y: int | None = Field(default=None, ge=0, le=4320)
    text: str | None = Field(default=None, max_length=4096)
    keys: tuple[str, ...] = ()
    target_ref: str | None = Field(default=None, max_length=128)
    direction: str | None = Field(default=None, max_length=16)
    amount: int = Field(default=0, ge=0, le=10000)

    def to_contract(self) -> GuiActionSpec:
        """Convert this action into the shared `GuiActionSpec` contract."""
        return GuiActionSpec(
            kind=GuiActionKind(self.kind.value),
            x=self.x,
            y=self.y,
            to_x=self.to_x,
            to_y=self.to_y,
            text=self.text,
            keys=self.keys,
            target_ref=self.target_ref,
            direction=self.direction,
            amount=self.amount,
        )

    @classmethod
    def from_contract(cls, spec: GuiActionSpec) -> Action:
        """Construct an `Action` from a shared `GuiActionSpec` contract."""
        return cls(
            kind=ActionKind(spec.kind.value),
            x=spec.x,
            y=spec.y,
            to_x=spec.to_x,
            to_y=spec.to_y,
            text=spec.text,
            keys=spec.keys,
            target_ref=spec.target_ref,
            direction=spec.direction,
            amount=spec.amount,
        )


class ActionResult(BaseModel):
    """Result returned by executing a single GUI action."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    error: str | None = Field(default=None, max_length=512)
    post_observation: Observation | None = None
    screen_changed: bool = True
    takeover_required: GuiTakeoverTrigger | None = None


__all__ = [
    "A11yNode",
    "Action",
    "ActionKind",
    "ActionResult",
    "BoundingBox",
    "Observation",
    "OcrBlock",
    "Point",
    "WindowInfo",
]
