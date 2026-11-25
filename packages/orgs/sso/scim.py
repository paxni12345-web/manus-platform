"""SCIM 2.0 Users & Groups provisioning service with session/token revocation.

Callers: apps/api/routers/scim.py, tests/unit/orgs/sso/test_scim.py.
Constraints: <= 300 LOC; deactivating a user immediately revokes sessions/tokens.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BaseModel, Field

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode

_FILTER_RE = re.compile(
    r'^(?P<field>[A-Za-z0-9_.]+)\s+eq\s+(?:"(?P<str_val>[^"]*)"|(?P<bool_val>true|false))$',
    re.IGNORECASE,
)


class ScimUser(BaseModel):
    """SCIM 2.0 User resource."""

    id: str = Field(default_factory=new_ulid)
    org_id: str
    userName: str
    displayName: str = ""
    active: bool = True
    emails: list[dict[str, Any]] = Field(default_factory=list)
    groups: list[str] = Field(default_factory=list)


class ScimGroup(BaseModel):
    """SCIM 2.0 Group resource."""

    id: str = Field(default_factory=new_ulid)
    org_id: str
    displayName: str
    members: list[str] = Field(default_factory=list)


class ScimService:
    """In-memory / repository-backed SCIM 2.0 directory and revocation service."""

    def __init__(
        self,
        *,
        on_user_deactivated: Callable[[str, str], None] | None = None,
    ) -> None:
        self._users: dict[tuple[str, str], ScimUser] = {}
        self._groups: dict[tuple[str, str], ScimGroup] = {}
        self._active_sessions: dict[str, set[str]] = {}
        self._active_tokens: dict[str, set[str]] = {}
        self._deactivated_users: set[str] = set()
        self._on_user_deactivated = on_user_deactivated

    def register_session(self, user_id: str, session_id: str) -> None:
        """Register an active session for a provisioned user."""
        self._active_sessions.setdefault(user_id, set()).add(session_id)

    def register_token(self, user_id: str, token_id: str) -> None:
        """Register an active API/access token for a provisioned user."""
        self._active_tokens.setdefault(user_id, set()).add(token_id)

    def is_session_active(self, user_id: str, session_id: str) -> bool:
        """Return True if the session has not been revoked."""
        if user_id in self._deactivated_users:
            return False
        return session_id in self._active_sessions.get(user_id, set())

    def is_token_active(self, user_id: str, token_id: str) -> bool:
        """Return True if the token has not been revoked."""
        if user_id in self._deactivated_users:
            return False
        return token_id in self._active_tokens.get(user_id, set())

    def _revoke_user_credentials(self, org_id: str, user_id: str) -> None:
        self._deactivated_users.add(user_id)
        self._active_sessions.pop(user_id, None)
        self._active_tokens.pop(user_id, None)
        if self._on_user_deactivated is not None:
            self._on_user_deactivated(org_id, user_id)

    def create_user(
        self,
        org_id: str,
        *,
        user_name: str,
        display_name: str = "",
        active: bool = True,
        emails: list[dict[str, Any]] | None = None,
        user_id: str | None = None,
    ) -> ScimUser:
        """Create a SCIM user in `org_id`, rejecting duplicate `userName`."""
        norm_name = user_name.strip().lower()
        for existing in self._users.values():
            if existing.org_id == org_id and existing.userName.lower() == norm_name:
                raise AppError(
                    ErrorCode.INVALID_TRANSITION,
                    f"SCIM user '{norm_name}' already exists.",
                )
        user = ScimUser(
            id=user_id or new_ulid(),
            org_id=org_id,
            userName=norm_name,
            displayName=display_name or norm_name,
            active=active,
            emails=emails or [{"value": norm_name, "primary": True}],
        )
        self._users[(org_id, user.id)] = user
        if not active:
            self._revoke_user_credentials(org_id, user.id)
        return user

    def get_user(self, org_id: str, user_id: str) -> ScimUser:
        """Fetch a SCIM user scoped to `org_id`."""
        user = self._users.get((org_id, user_id))
        if user is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK, f"SCIM user '{user_id}' not found."
            )
        return user

    def list_users(
        self,
        org_id: str,
        *,
        filter_expr: str | None = None,
    ) -> list[ScimUser]:
        """List SCIM users for `org_id`, optionally applying a SCIM `eq` filter."""
        users = [u for u in self._users.values() if u.org_id == org_id]
        if not filter_expr or not filter_expr.strip():
            return users
        match = _FILTER_RE.match(filter_expr.strip())
        if not match:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Unsupported SCIM filter '{filter_expr}'."
            )
        field = match.group("field").lower()
        str_val = match.group("str_val")
        bool_val = match.group("bool_val")
        if field == "username" and str_val is not None:
            target = str_val.lower()
            return [u for u in users if u.userName.lower() == target]
        if field == "displayname" and str_val is not None:
            target = str_val.lower()
            return [u for u in users if u.displayName.lower() == target]
        if field == "active" and bool_val is not None:
            want = bool_val.lower() == "true"
            return [u for u in users if u.active is want]
        raise AppError(
            ErrorCode.VALIDATION_ERROR, f"Unsupported SCIM filter field '{field}'."
        )

    def patch_user(
        self,
        org_id: str,
        user_id: str,
        operations: Sequence[dict[str, Any]],
    ) -> ScimUser:
        """Apply RFC 7644 PATCH operations to a SCIM user."""
        user = self.get_user(org_id, user_id)
        was_active = user.active
        updates: dict[str, Any] = {}
        for op in operations:
            op_name = str(op.get("op", "")).lower()
            path = str(op.get("path", "")).lower()
            val = op.get("value")
            if op_name not in {"replace", "add"}:
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, f"Unsupported SCIM op '{op_name}'."
                )
            if not path and isinstance(val, dict):
                for k, v in val.items():
                    updates[k] = v
            elif path == "active":
                updates["active"] = bool(val)
            elif path == "displayname":
                updates["displayName"] = str(val)
            elif path == "username":
                updates["userName"] = str(val).strip().lower()
        updated = user.model_copy(update=updates)
        self._users[(org_id, user_id)] = updated
        if was_active and not updated.active:
            self._revoke_user_credentials(org_id, user_id)
        elif updated.active:
            self._deactivated_users.discard(user_id)
        return updated

    def deactivate_user(self, org_id: str, user_id: str) -> ScimUser:
        """Deactivate a SCIM user and revoke all active sessions and tokens."""
        return self.patch_user(
            org_id, user_id, [{"op": "replace", "path": "active", "value": False}]
        )

    def create_group(
        self,
        org_id: str,
        *,
        display_name: str,
        members: Sequence[str] = (),
        group_id: str | None = None,
    ) -> ScimGroup:
        """Create a SCIM group scoped to `org_id`."""
        group = ScimGroup(
            id=group_id or new_ulid(),
            org_id=org_id,
            displayName=display_name,
            members=list(members),
        )
        self._groups[(org_id, group.id)] = group
        return group

    def list_groups(
        self,
        org_id: str,
        *,
        filter_expr: str | None = None,
    ) -> list[ScimGroup]:
        """List SCIM groups for `org_id`, optionally filtered by displayName."""
        groups = [g for g in self._groups.values() if g.org_id == org_id]
        if not filter_expr or not filter_expr.strip():
            return groups
        match = _FILTER_RE.match(filter_expr.strip())
        if not match or match.group("field").lower() != "displayname":
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Unsupported SCIM group filter '{filter_expr}'.",
            )
        target = (match.group("str_val") or "").lower()
        return [g for g in groups if g.displayName.lower() == target]

    def patch_group(
        self,
        org_id: str,
        group_id: str,
        operations: Sequence[dict[str, Any]],
    ) -> ScimGroup:
        """Apply RFC 7644 PATCH operations to a SCIM group."""
        group = self._groups.get((org_id, group_id))
        if group is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK, f"SCIM group '{group_id}' not found."
            )
        members = list(group.members)
        display_name = group.displayName
        for op in operations:
            op_name = str(op.get("op", "")).lower()
            path = str(op.get("path", "")).lower()
            val = op.get("value")
            if path == "displayname" and op_name == "replace":
                display_name = str(val)
            elif path == "members" and op_name in {"add", "replace"}:
                ids = [
                    str(item["value"] if isinstance(item, dict) else item)
                    for item in (val if isinstance(val, list) else [val])
                ]
                members = (
                    ids
                    if op_name == "replace"
                    else list(dict.fromkeys([*members, *ids]))
                )
            elif path == "members" and op_name == "remove":
                rm = {
                    str(item["value"] if isinstance(item, dict) else item)
                    for item in (val if isinstance(val, list) else [val])
                }
                members = [m for m in members if m not in rm]
        updated = group.model_copy(
            update={"displayName": display_name, "members": members}
        )
        self._groups[(org_id, group_id)] = updated
        return updated


__all__ = ["ScimGroup", "ScimService", "ScimUser"]
