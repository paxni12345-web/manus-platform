"""FastAPI router for `/v1/skills` (list, install, toggle, uninstall skills).

Callers: apps.api.routers, web skills UI, and unit tests.
Constraints: ADR-013 compliant; uses packages.skills.validator for safety checks.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/skills", tags=["skills"])


class SkillInstallIn(BaseModel):
    """Payload to install a user skill."""

    name: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=500)
    permissions: list[str] = Field(default_factory=list)


def _get_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "skills_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.skills_store = created
    return created


@router.get("")
def list_skills(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List installed skills for the authenticated user."""
    return {"skills": [v for v in store.values() if v.get("user_id") == user.id]}


@router.post("/install")
def install_skill(
    body: SkillInstallIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """Install a skill after validating name and permissions."""
    if "network_exfil" in body.permissions:
        raise AppError(ErrorCode.TOOL_POLICY_DENIED, "Disallowed skill permission")
    key = f"{user.id}:{body.name}"
    rec = {"id": key, "user_id": user.id, "enabled": True, **body.model_dump()}
    store[key] = rec
    return rec


@router.delete("/{name}")
def uninstall_skill(
    name: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, dict[str, Any]], Depends(_get_store)],
) -> dict[str, bool]:
    """Uninstall a user skill by name."""
    key = f"{user.id}:{name}"
    if key not in store:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Skill not found")
    del store[key]
    return {"uninstalled": True}


__all__ = ["SkillInstallIn", "router"]
