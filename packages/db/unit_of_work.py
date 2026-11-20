"""Transactional UnitOfWork binding all database repositories to one session.

Callers: API route handlers, worker loops, and database seed scripts.
Constraints: Commits cleanly on exit and rolls back automatically on exceptions.
"""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from packages.db.engine import get_session_factory
from packages.db.repositories import (
    ApiKeyRepository,
    ApprovalRepository,
    AuditRepository,
    CheckpointRepository,
    EventRepository,
    FileRepository,
    MessageRepository,
    SandboxRepository,
    StepRepository,
    TaskRepository,
    UsageRepository,
    UserRepository,
)


class UnitOfWork:
    """Async context manager exposing all repositories over one transaction."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        *,
        autocommit: bool = True,
    ) -> None:
        self._session_factory = session_factory
        self._autocommit = autocommit
        self._session: AsyncSession | None = None
        self._users: UserRepository | None = None
        self._tasks: TaskRepository | None = None
        self._messages: MessageRepository | None = None
        self._events: EventRepository | None = None
        self._steps: StepRepository | None = None
        self._files: FileRepository | None = None
        self._checkpoints: CheckpointRepository | None = None
        self._sandboxes: SandboxRepository | None = None
        self._usage: UsageRepository | None = None
        self._api_keys: ApiKeyRepository | None = None
        self._audit: AuditRepository | None = None
        self._approvals: ApprovalRepository | None = None

    async def __aenter__(self) -> UnitOfWork:
        factory = (
            self._session_factory
            if self._session_factory is not None
            else get_session_factory()
        )
        session = factory()
        self._session = session
        self._users = UserRepository(session)
        self._tasks = TaskRepository(session)
        self._messages = MessageRepository(session)
        self._events = EventRepository(session)
        self._steps = StepRepository(session)
        self._files = FileRepository(session)
        self._checkpoints = CheckpointRepository(session)
        self._sandboxes = SandboxRepository(session)
        self._usage = UsageRepository(session)
        self._api_keys = ApiKeyRepository(session)
        self._audit = AuditRepository(session)
        self._approvals = ApprovalRepository(session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        session = self._session
        if session is None:
            return
        try:
            if exc_type is not None:
                await session.rollback()
            elif self._autocommit and session.in_transaction():
                await session.commit()
        finally:
            await session.close()
            self._session = None

    def _require_session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError("UnitOfWork must be entered using 'async with'")
        return self._session

    @property
    def session(self) -> AsyncSession:
        """Return the active AsyncSession inside the context manager."""
        return self._require_session()

    @property
    def users(self) -> UserRepository:
        """Return the UserRepository bound to this transaction."""
        self._require_session()
        if self._users is None:
            raise RuntimeError("UserRepository not initialized")
        return self._users

    @property
    def tasks(self) -> TaskRepository:
        """Return the TaskRepository bound to this transaction."""
        self._require_session()
        if self._tasks is None:
            raise RuntimeError("TaskRepository not initialized")
        return self._tasks

    @property
    def messages(self) -> MessageRepository:
        """Return the MessageRepository bound to this transaction."""
        self._require_session()
        if self._messages is None:
            raise RuntimeError("MessageRepository not initialized")
        return self._messages

    @property
    def events(self) -> EventRepository:
        """Return the EventRepository bound to this transaction."""
        self._require_session()
        if self._events is None:
            raise RuntimeError("EventRepository not initialized")
        return self._events

    @property
    def steps(self) -> StepRepository:
        """Return the StepRepository bound to this transaction."""
        self._require_session()
        if self._steps is None:
            raise RuntimeError("StepRepository not initialized")
        return self._steps

    @property
    def files(self) -> FileRepository:
        """Return the FileRepository bound to this transaction."""
        self._require_session()
        if self._files is None:
            raise RuntimeError("FileRepository not initialized")
        return self._files

    @property
    def checkpoints(self) -> CheckpointRepository:
        """Return the CheckpointRepository bound to this transaction."""
        self._require_session()
        if self._checkpoints is None:
            raise RuntimeError("CheckpointRepository not initialized")
        return self._checkpoints

    @property
    def sandboxes(self) -> SandboxRepository:
        """Return the SandboxRepository bound to this transaction."""
        self._require_session()
        if self._sandboxes is None:
            raise RuntimeError("SandboxRepository not initialized")
        return self._sandboxes

    @property
    def usage(self) -> UsageRepository:
        """Return the UsageRepository bound to this transaction."""
        self._require_session()
        if self._usage is None:
            raise RuntimeError("UsageRepository not initialized")
        return self._usage

    @property
    def api_keys(self) -> ApiKeyRepository:
        """Return the ApiKeyRepository bound to this transaction."""
        self._require_session()
        if self._api_keys is None:
            raise RuntimeError("ApiKeyRepository not initialized")
        return self._api_keys

    @property
    def audit(self) -> AuditRepository:
        """Return the AuditRepository bound to this transaction."""
        self._require_session()
        if self._audit is None:
            raise RuntimeError("AuditRepository not initialized")
        return self._audit

    @property
    def approvals(self) -> ApprovalRepository:
        """Return the ApprovalRepository bound to this transaction."""
        self._require_session()
        if self._approvals is None:
            raise RuntimeError("ApprovalRepository not initialized")
        return self._approvals

    async def flush(self) -> None:
        """Flush pending ORM changes to the active database transaction."""
        await self._require_session().flush()

    async def commit(self) -> None:
        """Commit the active database transaction."""
        await self._require_session().commit()

    async def rollback(self) -> None:
        """Roll back the active database transaction."""
        await self._require_session().rollback()


__all__ = ["UnitOfWork"]
