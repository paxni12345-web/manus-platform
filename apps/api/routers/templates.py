"""FastAPI router for `/v1/templates` (list, get, instantiate TaskTemplates).

Callers: apps.api.routers, web templates UI, and unit tests.
Constraints: ADR-013 compliant; delegates validation to TemplateService.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from apps.api.services.template_service import TemplateService

router = APIRouter(prefix="/v1/templates", tags=["templates"])


class TemplateInstantiateIn(BaseModel):
    """Variables for instantiating a TaskTemplate."""

    variables: dict[str, Any] = Field(default_factory=dict)


def get_template_service(request: Request) -> TemplateService:
    """Resolve TemplateService from app state or instantiate default."""
    if (svc := _state_attr(request, "template_service")) is not None:
        return svc  # type: ignore[no-any-return]
    return TemplateService()


@router.get("")
def list_templates(
    service: Annotated[TemplateService, Depends(get_template_service)],
) -> dict[str, Any]:
    """List available task templates."""
    return {"templates": [asdict(t) for t in service.list_templates()]}


@router.post("/{template_id}/instantiate")
def instantiate_template(
    template_id: str,
    body: TemplateInstantiateIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    service: Annotated[TemplateService, Depends(get_template_service)],
) -> dict[str, Any]:
    """Validate variables and render a runnable task payload."""
    res = service.instantiate(template_id, body.variables)
    return {"user_id": user.id, **res}


__all__ = ["TemplateInstantiateIn", "get_template_service", "router"]
