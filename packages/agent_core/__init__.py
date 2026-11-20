"""Public exports for the agent_core ReAct loop, state machine, planning, and runtime.

Callers: apps/worker, apps/cli, scripts, evals, and unit/integration tests.
Constraints: Barrel re-exports only; no network or DB I/O on import; <250 LOC.
"""

from __future__ import annotations

from packages.agent_core.budget import (
    Budget,
    BudgetDimension,
    BudgetExceededError,
    BudgetRemaining,
    BudgetStatus,
    BudgetTracker,
)
from packages.agent_core.cancel_token import (
    CancelListener,
    CancelToken,
    TaskCancelledError,
)
from packages.agent_core.checkpointer import (
    Checkpointer,
    CheckpointRepoPort,
    InMemoryCheckpointRepo,
)
from packages.agent_core.context_builder import BuiltAgentContext, ContextBuilder
from packages.agent_core.error_recovery import (
    ErrorRecoveryManager,
    ErrorSource,
    RecoveryDecision,
    RecoveryStrategy,
)
from packages.agent_core.event_emitter import (
    EventEmitError,
    EventEmitter,
    EventRepoPort,
    InMemoryEventRepo,
)
from packages.agent_core.idempotency import (
    FINAL_DEDUPE_STATUSES,
    CachedStepOutcome,
    StepIdempotencyStore,
    StepRepoPort,
)
from packages.agent_core.language import (
    DEFAULT_LANGUAGE,
    detect_language,
    resolve_response_language,
)
from packages.agent_core.loop import AgentLoop, LoopResult
from packages.agent_core.loop_detector import (
    LoopDetectionResult,
    LoopDetector,
    LoopPattern,
    LoopResolutionAction,
)
from packages.agent_core.modes import (
    DEEP_MODE_POLICY,
    FAST_MODE_POLICY,
    MODE_POLICIES,
    ModePolicy,
    get_mode_policy,
    resolve_task_budget,
)
from packages.agent_core.plan_store import PlanStore
from packages.agent_core.planner import (
    Planner,
    build_default_plan,
    parse_plan_output,
    resolve_user_goal,
    should_skip_planning,
)
from packages.agent_core.prompt_builder import PromptBuilder
from packages.agent_core.reflector import (
    FailureRecord,
    ReflectionAction,
    ReflectionDecision,
    Reflector,
)
from packages.agent_core.runtime import AgentRuntime, run_task
from packages.agent_core.state import (
    AgentRuntimeState,
    AgentState,
    PendingApproval,
)
from packages.agent_core.state_machine import (
    InvalidTransitionError,
    TaskRepoPort,
    TaskStateMachine,
)
from packages.agent_core.step_runner import StepOutcome, StepRunner
from packages.agent_core.tool_dispatcher import (
    BatchDispatchOutcome,
    DispatchStatus,
    ToolDispatcher,
    ToolDispatchOutcome,
)

__all__ = [
    "DEEP_MODE_POLICY",
    "DEFAULT_LANGUAGE",
    "FAST_MODE_POLICY",
    "FINAL_DEDUPE_STATUSES",
    "MODE_POLICIES",
    "AgentLoop",
    "AgentRuntime",
    "AgentRuntimeState",
    "AgentState",
    "BatchDispatchOutcome",
    "Budget",
    "BudgetDimension",
    "BudgetExceededError",
    "BudgetRemaining",
    "BudgetStatus",
    "BudgetTracker",
    "BuiltAgentContext",
    "CachedStepOutcome",
    "CancelListener",
    "CancelToken",
    "CheckpointRepoPort",
    "Checkpointer",
    "ContextBuilder",
    "DispatchStatus",
    "ErrorRecoveryManager",
    "ErrorSource",
    "EventEmitError",
    "EventEmitter",
    "EventRepoPort",
    "FailureRecord",
    "InMemoryCheckpointRepo",
    "InMemoryEventRepo",
    "InvalidTransitionError",
    "LoopDetectionResult",
    "LoopDetector",
    "LoopPattern",
    "LoopResolutionAction",
    "LoopResult",
    "ModePolicy",
    "PendingApproval",
    "PlanStore",
    "Planner",
    "PromptBuilder",
    "RecoveryDecision",
    "RecoveryStrategy",
    "ReflectionAction",
    "ReflectionDecision",
    "Reflector",
    "StepIdempotencyStore",
    "StepOutcome",
    "StepRepoPort",
    "StepRunner",
    "TaskCancelledError",
    "TaskRepoPort",
    "TaskStateMachine",
    "ToolDispatchOutcome",
    "ToolDispatcher",
    "build_default_plan",
    "detect_language",
    "get_mode_policy",
    "parse_plan_output",
    "resolve_response_language",
    "resolve_task_budget",
    "resolve_user_goal",
    "run_task",
    "should_skip_planning",
]
