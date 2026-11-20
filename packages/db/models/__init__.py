"""ORM model registry for the Manus-like agent platform database layer.

Re-exports Base and every table model so Alembic metadata discovery loads all tables.
"""

from __future__ import annotations

from packages.db.base import Base
from packages.db.models.api_key import ApiKeyModel
from packages.db.models.approval import ApprovalModel
from packages.db.models.audit_log import AuditLogModel
from packages.db.models.checkpoint import CheckpointModel
from packages.db.models.event import EventModel
from packages.db.models.file import FileModel
from packages.db.models.message import MessageModel
from packages.db.models.sandbox import SandboxModel
from packages.db.models.step import StepModel
from packages.db.models.subscription import PlanModel, SubscriptionModel
from packages.db.models.task import TaskModel
from packages.db.models.usage_ledger import UsageLedgerModel
from packages.db.models.user import UserModel

__all__ = [
    "ApiKeyModel",
    "ApprovalModel",
    "AuditLogModel",
    "Base",
    "CheckpointModel",
    "EventModel",
    "FileModel",
    "MessageModel",
    "PlanModel",
    "SandboxModel",
    "StepModel",
    "SubscriptionModel",
    "TaskModel",
    "UsageLedgerModel",
    "UserModel",
]
