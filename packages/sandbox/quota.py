"""Per-user and system-wide concurrent sandbox quota enforcement.

Callers: SandboxManager / worker task startup and API task admission checks.
Constraints: Raises retryable AppError(QUOTA_CONCURRENT_LIMIT, http_status=429).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxStatus
from packages.db.models.sandbox import SandboxModel
from packages.db.models.task import TaskModel
from packages.observability import get_logger

_logger = get_logger(__name__)

ACTIVE_SANDBOX_STATUSES: frozenset[str] = frozenset(
    {
        SandboxStatus.creating.value,
        SandboxStatus.ready.value,
        SandboxStatus.busy.value,
        SandboxStatus.idle.value,
    }
)


class SandboxQuotaConfig(BaseModel):
    """Maximum active concurrent sandboxes permitted per user and system-wide."""

    model_config = ConfigDict(frozen=True)

    max_per_user: int = Field(default=3, gt=0)
    max_system: int = Field(default=20, gt=0)
    count_warm_in_system: bool = False


class SandboxQuotaStatus(BaseModel):
    """Point-in-time concurrent sandbox utilization and admission verdict."""

    model_config = ConfigDict(frozen=True)

    user_id: str
    user_active: int = Field(ge=0)
    user_limit: int = Field(gt=0)
    system_active: int = Field(ge=0)
    system_limit: int = Field(gt=0)
    allowed: bool


class SandboxQuotaEnforcer:
    """Enforces per-user and system-wide concurrent sandbox caps."""

    def __init__(
        self,
        *,
        config: SandboxQuotaConfig | None = None,
        session: AsyncSession | None = None,
        uow_factory: Callable[[], AbstractAsyncContextManager[Any]] | None = None,
    ) -> None:
        self._config = config or SandboxQuotaConfig()
        self._session = session
        self._uow_factory = uow_factory
        self._active_leases: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def _query_counts_from_session(
        self, session: AsyncSession, user_id: str
    ) -> tuple[int, int]:
        user_stmt = (
            select(func.count(SandboxModel.id))
            .select_from(SandboxModel)
            .join(TaskModel, SandboxModel.task_id == TaskModel.id)
            .where(
                TaskModel.user_id == user_id,
                SandboxModel.status.in_(ACTIVE_SANDBOX_STATUSES),
            )
        )
        system_criteria = [SandboxModel.status.in_(ACTIVE_SANDBOX_STATUSES)]
        if not self._config.count_warm_in_system:
            system_criteria.append(SandboxModel.task_id.is_not(None))
        system_stmt = select(func.count(SandboxModel.id)).where(*system_criteria)
        user_active = int((await session.scalar(user_stmt)) or 0)
        system_active = int((await session.scalar(system_stmt)) or 0)
        return user_active, system_active

    async def _counts(self, user_id: str) -> tuple[int, int]:
        if self._uow_factory is not None:
            async with AsyncExitStack() as stack:
                uow = await stack.enter_async_context(self._uow_factory())
                sess: AsyncSession | None = getattr(
                    uow, "session", getattr(uow.sandboxes, "session", None)
                )
                if sess is not None:
                    return await self._query_counts_from_session(sess, user_id)
        if self._session is not None:
            async with self._lock:
                return await self._query_counts_from_session(self._session, user_id)
        async with self._lock:
            user_active = sum(
                1 for uid in self._active_leases.values() if uid == user_id
            )
            return user_active, len(self._active_leases)

    async def check(self, user_id: str) -> SandboxQuotaStatus:
        """Compute current concurrency counts and whether another sandbox fits."""
        if not user_id.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "user_id must be non-empty")
        user_active, system_active = await self._counts(user_id)
        allowed = (
            user_active < self._config.max_per_user
            and system_active < self._config.max_system
        )
        return SandboxQuotaStatus(
            user_id=user_id,
            user_active=user_active,
            user_limit=self._config.max_per_user,
            system_active=system_active,
            system_limit=self._config.max_system,
            allowed=allowed,
        )

    def _raise_exceeded(self, status: SandboxQuotaStatus) -> None:
        scope = "system" if status.system_active >= status.system_limit else "user"
        _logger.warning(
            "sandbox_quota.exceeded",
            user_id=status.user_id,
            scope=scope,
            user_active=status.user_active,
            user_limit=status.user_limit,
            system_active=status.system_active,
            system_limit=status.system_limit,
        )
        raise AppError(
            ErrorCode.QUOTA_CONCURRENT_LIMIT,
            f"Concurrent sandbox quota exceeded ({scope} limit reached).",
            details={
                "user_id": status.user_id,
                "scope": scope,
                "user_active": status.user_active,
                "user_limit": status.user_limit,
                "system_active": status.system_active,
                "system_limit": status.system_limit,
            },
            hint="Wait for an existing task sandbox to stop or complete and retry.",
        )

    async def enforce(self, user_id: str) -> SandboxQuotaStatus:
        """Verify quota availability or raise retryable QUOTA_CONCURRENT_LIMIT."""
        status = await self.check(user_id)
        if not status.allowed:
            self._raise_exceeded(status)
        return status

    async def acquire(self, user_id: str, sandbox_id: str) -> SandboxQuotaStatus:
        """Enforce quota and register sandbox_id in memory when using local tracking."""
        if self._session is not None or self._uow_factory is not None:
            return await self.enforce(user_id)
        async with self._lock:
            user_active = sum(
                1 for uid in self._active_leases.values() if uid == user_id
            )
            system_active = len(self._active_leases)
            allowed = (
                user_active < self._config.max_per_user
                and system_active < self._config.max_system
            )
            status = SandboxQuotaStatus(
                user_id=user_id,
                user_active=user_active + (1 if allowed else 0),
                user_limit=self._config.max_per_user,
                system_active=system_active + (1 if allowed else 0),
                system_limit=self._config.max_system,
                allowed=allowed,
            )
            if not allowed:
                self._raise_exceeded(status)
            self._active_leases[sandbox_id] = user_id
            return status

    async def release(self, sandbox_id: str) -> bool:
        """Remove a sandbox lease from local in-memory quota tracking."""
        async with self._lock:
            return self._active_leases.pop(sandbox_id, None) is not None


__all__ = [
    "ACTIVE_SANDBOX_STATUSES",
    "SandboxQuotaConfig",
    "SandboxQuotaEnforcer",
    "SandboxQuotaStatus",
]
