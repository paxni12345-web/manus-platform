"""Database repository exports for all platform persistence aggregates.

Callers: packages/db/unit_of_work.py, API/worker dependency providers, and tests.
Constraints: Re-exports only; contains no runtime side effects or engine creation.
"""

from __future__ import annotations

from packages.db.repositories.api_key_repo import ApiKeyRepository
from packages.db.repositories.approval_repo import ApprovalRepository
from packages.db.repositories.audit_repo import AuditRepository
from packages.db.repositories.base import BaseRepo, KeysetPage, is_postgresql
from packages.db.repositories.checkpoint_repo import CheckpointRepository
from packages.db.repositories.event_repo import EventRepository
from packages.db.repositories.file_repo import FileRepository
from packages.db.repositories.message_repo import MessageRepository
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.db.repositories.step_repo import StepRepository
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.usage_repo import UsageRepository
from packages.db.repositories.user_repo import UserRepository

__all__ = [
    "ApiKeyRepository",
    "ApprovalRepository",
    "AuditRepository",
    "BaseRepo",
    "CheckpointRepository",
    "EventRepository",
    "FileRepository",
    "KeysetPage",
    "MessageRepository",
    "SandboxRepository",
    "StepRepository",
    "TaskRepository",
    "UsageRepository",
    "UserRepository",
    "is_postgresql",
]
