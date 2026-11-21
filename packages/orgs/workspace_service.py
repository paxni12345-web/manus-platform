"""Shared organization workspaces, folders, and task sharing visibility.

Callers: apps/api/routers/workspaces.py and unit tests.
Constraints: Members see only workspaces shared with them or org-wide; <= 280 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Permission
from packages.orgs.rbac import require_permission


@dataclass(slots=True)
class Workspace:
    """Shared collaborative workspace inside an organization."""

    id: str
    org_id: str
    name: str
    created_by: str
    created_at: datetime
    org_wide: bool = False
    member_ids: set[str] = field(default_factory=set)
    folders: set[str] = field(default_factory=set)
    task_ids: set[str] = field(default_factory=set)


class WorkspaceService:
    """Manages shared workspaces, folders, and per-workspace access control."""

    def __init__(self) -> None:
        self._workspaces: dict[str, Workspace] = {}

    def create_workspace(
        self,
        actor: Member,
        name: str,
        *,
        org_wide: bool = False,
    ) -> Workspace:
        """Create a workspace owned by actor's organization."""
        require_permission(actor, Permission.tasks_write)
        ws = Workspace(
            id=new_ulid(),
            org_id=actor.org_id,
            name=name.strip(),
            created_by=actor.user_id,
            created_at=datetime.now(tz=UTC),
            org_wide=org_wide,
            member_ids={actor.user_id},
        )
        self._workspaces[ws.id] = ws
        return ws

    def add_folder(
        self, workspace_id: str, actor: Member, folder_name: str
    ) -> Workspace:
        """Create a folder inside a workspace the actor can access."""
        ws = self._require_access(workspace_id, actor, write=True)
        ws.folders.add(folder_name.strip())
        return ws

    def share_task(self, workspace_id: str, actor: Member, task_id: str) -> Workspace:
        """Attach a task to a shared workspace."""
        ws = self._require_access(workspace_id, actor, write=True)
        ws.task_ids.add(task_id)
        return ws

    def grant_member_access(
        self, workspace_id: str, actor: Member, user_id: str
    ) -> Workspace:
        """Grant another org member access to this workspace."""
        ws = self._require_access(workspace_id, actor, write=True)
        ws.member_ids.add(user_id)
        return ws

    def list_visible_workspaces(self, actor: Member) -> list[Workspace]:
        """Return workspaces in actor's org that are org-wide or shared with actor."""
        require_permission(actor, Permission.org_read)
        return [
            ws
            for ws in self._workspaces.values()
            if ws.org_id == actor.org_id
            and (ws.org_wide or actor.user_id in ws.member_ids)
        ]

    def get_workspace(self, workspace_id: str, actor: Member) -> Workspace:
        """Return workspace if visible to actor."""
        return self._require_access(workspace_id, actor, write=False)

    def _require_access(
        self, workspace_id: str, actor: Member, *, write: bool
    ) -> Workspace:
        perm = Permission.tasks_write if write else Permission.tasks_read
        require_permission(actor, perm)
        ws = self._workspaces.get(workspace_id)
        if ws is None or ws.org_id != actor.org_id:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED, "Workspace not found or forbidden"
            )
        if not ws.org_wide and actor.user_id not in ws.member_ids:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED, "No access to this workspace"
            )
        return ws


__all__ = ["Workspace", "WorkspaceService"]
