"""Abstract Tool contract, ToolContext runtime container, and Port protocols.

Callers: All tool implementations, ToolRegistry, ToolExecutor, and agent_core.
Constraints: Zero upward imports into agent_core or apps; zero eager I/O.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from copy import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Protocol, runtime_checkable

from pydantic import BaseModel

from packages.contracts.common import (
    JsonDict,
    SandboxId,
    StepId,
    TaskId,
    UserId,
    new_step_id,
)
from packages.contracts.task import TaskMode
from packages.contracts.tool import (
    AuditSink,
    EventEmitterPort,
    FinishPort,
    PlanPort,
    RiskLevel,
    SubagentPort,
    ToolResult,
    ToolSpec,
)
from packages.tools.errors import ToolArgumentError
from packages.tools.schema_utils import validate_args as validate_model_args

if TYPE_CHECKING:
    from packages.config import Settings


@runtime_checkable
class ArtifactStorePort(Protocol):
    """Port for storing and retrieving full tool outputs and artifacts."""

    async def put_bytes(
        self, key: str, data: bytes, *, content_type: str = "application/octet-stream"
    ) -> str: ...

    async def get_bytes(self, key: str) -> bytes: ...


@runtime_checkable
class SandboxPort(Protocol):
    """Structural sandbox interface hidden behind sandbox_binding.SandboxBinding."""

    @property
    def task_id(self) -> str: ...

    async def exec_shell(
        self,
        command: str,
        *,
        cwd: str = "/workspace",
        timeout_s: int = 60,
        env: dict[str, str] | None = None,
        background: bool = False,
        session_id: str | None = None,
    ) -> JsonDict: ...

    async def read_file(
        self, path: str, *, start_line: int = 1, end_line: int | None = None
    ) -> JsonDict: ...

    async def write_file(
        self, path: str, content: str, *, create_dirs: bool = True
    ) -> JsonDict: ...

    async def python_exec(
        self, code: str, *, cwd: str = "/workspace", timeout_s: int = 60
    ) -> JsonDict: ...

    async def browser(
        self, action: str, payload: dict[str, Any] | None = None
    ) -> JsonDict: ...

    async def write_stdin(self, session_id: str, data: str) -> JsonDict: ...

    async def kill_session(self, session_id: str) -> JsonDict: ...

    async def list_ports(self) -> list[JsonDict]: ...

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        idempotent: bool = False,
        timeout_s: float | None = None,
    ) -> JsonDict: ...


@dataclass(slots=True)
class ToolContext:
    """Execution context injected into every Tool.run invocation."""

    task_id: TaskId | str
    step_id: StepId | str = field(default_factory=new_step_id)
    sandbox: SandboxPort | None = None
    event_emitter: EventEmitterPort | None = None
    settings: Settings | None = None
    sandbox_id: SandboxId | str | None = None
    workspace_dir: Path | str | None = None
    user_id: UserId | str | None = None
    mode: TaskMode = TaskMode.fast
    plan_port: PlanPort | None = None
    subagent_port: SubagentPort | None = None
    finish_port: FinishPort | None = None
    audit_sink: AuditSink | None = None
    result_store: ArtifactStorePort | None = None
    extra: JsonDict = field(default_factory=dict)

    @property
    def resolved_task_id(self) -> TaskId:
        """Return task_id coerced to contracts TaskId."""
        return TaskId(str(self.task_id))

    @property
    def resolved_step_id(self) -> StepId:
        """Return step_id coerced to contracts StepId."""
        return StepId(str(self.step_id))

    @property
    def workspace_path(self) -> Path | None:
        """Return workspace_dir normalized as a Path when configured."""
        return Path(self.workspace_dir) if self.workspace_dir is not None else None

    def with_step(self, step_id: StepId | str) -> ToolContext:
        """Return a shallow copy of this context bound to a new step_id."""
        cloned = copy(self)
        cloned.step_id = step_id
        return cloned


class Tool(ABC):
    """Abstract base class implemented by all platform tools."""

    args_schema: ClassVar[type[BaseModel] | None] = None
    args_model: ClassVar[type[BaseModel] | None] = None

    @abstractmethod
    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata and parameter JSON schema."""

    @property
    def name(self) -> str:
        """Return the tool's unique registered name."""
        return self.spec().name

    @property
    def risk(self) -> RiskLevel:
        """Return the tool's declared security risk tier."""
        return self.spec().risk

    @property
    def timeout_s(self) -> int:
        """Return default timeout budget in seconds."""
        return self.spec().timeout_s

    @property
    def read_only(self) -> bool:
        """Return True if the tool causes no side effects."""
        return self.spec().read_only

    def validate_args(self, raw_args: Mapping[str, Any] | BaseModel) -> Any:
        """Validate and coerce raw tool arguments before execution."""
        model = self.args_model or self.args_schema
        if model is None:
            if isinstance(raw_args, BaseModel):
                return raw_args.model_dump()
            if isinstance(raw_args, Mapping):
                return dict(raw_args)
            raise ToolArgumentError(
                f"Tool {self.name!r} arguments must be an object/mapping",
                hint="Provide a JSON object matching the tool parameter schema.",
            )

        payload: Mapping[str, Any] | BaseModel
        if isinstance(raw_args, BaseModel) and not isinstance(raw_args, model):
            payload = raw_args.model_dump()
        else:
            payload = raw_args
        return validate_model_args(model, payload, tool_name=self.name)

    @abstractmethod
    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        """Execute the tool with validated arguments and task context."""


BaseTool = Tool

__all__ = ["ArtifactStorePort", "BaseTool", "SandboxPort", "Tool", "ToolContext"]
