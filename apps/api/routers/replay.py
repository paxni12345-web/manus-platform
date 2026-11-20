"""Task replay endpoint serving ordered timeline events, files, and frames.

Delegates owner verification, event ordering, and frame indexing to
``ReplayService`` for deterministic playback of finished or running tasks.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.services.replay_service import ReplayService, TaskReplayResponse

router = APIRouter(prefix="/v1/tasks", tags=["replay"])


@router.get("/{task_id}/replay", response_model=TaskReplayResponse)
async def get_task_replay(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
    since_seq: Annotated[int, Query(ge=0)] = 0,
) -> TaskReplayResponse:
    """Return ordered replay timeline, task files, and browser frames index."""
    service = ReplayService()
    return await service.build_replay(
        uow,
        task_id=task_id,
        user_id=user.id,
        since_seq=since_seq,
    )


__all__ = ["router"]
