"""Base GuiEnvironment protocol, screenshot/a11y/snapshot models, and runner port."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import UtcDateTime, new_ulid, utc_now
from packages.contracts.gui import GuiActionOutcome, GuiActionSpec, GuiEnvKind


class GuiScreenshot(BaseModel):
    """Captured GUI frame with dimensions and content digest."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    image_bytes: bytes
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    mime_type: str = "image/png"
    hash_digest: str


class GuiA11yNode(BaseModel):
    """Normalized accessibility tree node across desktop and mobile environments."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    node_id: str
    role: str
    name: str
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(ge=0)
    height: int = Field(ge=0)


class GuiSnapshot(BaseModel):
    """Restorable checkpoint of a GUI environment."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    snapshot_id: str = Field(default_factory=new_ulid)
    env_id: str
    env_kind: GuiEnvKind
    label: str = ""
    created_at: UtcDateTime = Field(default_factory=utc_now)
    metadata: dict[str, str] = Field(default_factory=dict)


@runtime_checkable
class CommandRunner(Protocol):
    """Async command execution port for sandboxed GUI tools (Xvfb, adb, etc.)."""

    async def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
    ) -> tuple[int, bytes, bytes]:
        """Run a command and return (returncode, stdout, stderr)."""


class SubprocessCommandRunner:
    """Default asyncio subprocess runner for sandboxed command execution."""

    async def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
    ) -> tuple[int, bytes, bytes]:
        """Execute argv via asyncio.create_subprocess_exec without shell."""
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=dict(env) if env is not None else None,
        )
        stdout, stderr = await proc.communicate()
        return (proc.returncode or 0), stdout, stderr


@runtime_checkable
class GuiEnvironment(Protocol):
    """Unified interface for sandboxed Linux, Android, and Windows GUI runtimes."""

    @property
    def env_id(self) -> str:
        """Unique identifier for this environment instance."""

    @property
    def env_kind(self) -> GuiEnvKind:
        """Environment provider kind."""

    @property
    def is_running(self) -> bool:
        """Whether the environment is currently started and healthy."""

    async def start(self) -> None:
        """Boot the GUI environment."""

    async def stop(self) -> None:
        """Tear down the GUI environment and release resources."""

    async def reset(self) -> None:
        """Reset transient state so a pooled environment can be reused cleanly."""

    async def screenshot(self) -> GuiScreenshot:
        """Capture the current screen."""

    async def act(self, action: GuiActionSpec) -> GuiActionOutcome:
        """Execute a single GUI action."""

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        """Return visible accessibility nodes."""

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        """Create a restorable snapshot of the environment."""

    async def restore(self, snapshot: GuiSnapshot) -> None:
        """Restore environment state from a snapshot."""
