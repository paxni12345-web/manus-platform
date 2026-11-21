"""Toolserver router for listing and safely streaming screen recordings & HAR files.

Callers: packages/sandbox/toolserver/app.py and unit tests.
Constraints: Strict path guard inside recordings_dir; zero DB/secrets; <100 LOC.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

_ALLOWED_SUFFIXES = frozenset({".mp4", ".har", ".json"})


def _resolve_recording(recordings_dir: Path, recording_id: str) -> Path:
    if (
        not recording_id
        or "/" in recording_id
        or "\\" in recording_id
        or ".." in recording_id
    ):
        raise HTTPException(status_code=400, detail="invalid_recording_id")
    root = recordings_dir.resolve()
    candidate = (root / recording_id).resolve()
    if candidate.parent != root and root not in candidate.parents:
        raise HTTPException(status_code=403, detail="path_escape_denied")
    if candidate.suffix.lower() not in _ALLOWED_SUFFIXES:
        raise HTTPException(status_code=400, detail="unsupported_recording_type")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="recording_not_found")
    return candidate


def build_recordings_router(recordings_dir: Path) -> APIRouter:
    """Build `/recordings` router serving MP4 and HAR files safely."""
    router = APIRouter(prefix="/recordings", tags=["recordings"])

    @router.get("")
    def list_recordings() -> dict[str, Any]:
        if not recordings_dir.is_dir():
            return {"recordings": []}
        items = sorted(
            p.name
            for p in recordings_dir.iterdir()
            if p.is_file() and p.suffix.lower() in _ALLOWED_SUFFIXES
        )
        return {"recordings": items}

    @router.get("/{recording_id}")
    def get_recording(recording_id: str) -> FileResponse:
        path = _resolve_recording(recordings_dir, recording_id)
        media = "video/mp4" if path.suffix.lower() == ".mp4" else "application/json"
        return FileResponse(path=path, media_type=media, filename=path.name)

    return router
