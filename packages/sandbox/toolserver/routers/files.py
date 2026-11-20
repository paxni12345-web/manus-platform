"""FastAPI router for workspace-confined file operations and document extraction.

Callers: Toolserver FastAPI app assembly and workspace file endpoints.
Constraints: Enforces packages.security.path_guard plus file_ops confinement.
"""

from __future__ import annotations

import importlib
from typing import Any

from packages.contracts.errors import AppError
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.sandbox.toolserver.schemas import (
    DocExtractRequest,
    DocExtractResponse,
    FileEditRequest,
    FileEntry,
    FileMutationResponse,
    FileReadResponse,
    FileSearchMatch,
    FileSearchRequest,
    FileWriteRequest,
)
from packages.sandbox.toolserver.services.doc_extract import extract_document
from packages.sandbox.toolserver.services.file_ops import (
    WorkspaceFileOps,
    WorkspacePathError,
)
from packages.security.path_guard import resolve_in_workspace


def _to_relative_workspace_path(raw: str) -> str:
    """Normalize /workspace-prefixed paths into workspace-relative POSIX form."""
    cleaned = raw.strip()
    if cleaned in ("", ".", "/workspace"):
        return "."
    if cleaned.startswith("/workspace/"):
        return cleaned.removeprefix("/workspace/")
    return cleaned


def _guard_path(raw: str, config: ToolServerConfig, *, allow_root: bool = False) -> str:
    rel = _to_relative_workspace_path(raw)
    resolve_in_workspace(rel, config.workspace_root, allow_root=allow_root)
    return rel


def build_files_router(config: ToolServerConfig, file_ops: WorkspaceFileOps) -> Any:
    """Build FastAPI router exposing /files CRUD, list, search, and extract routes."""
    fastapi = importlib.import_module("fastapi")
    http_exc = fastapi.HTTPException
    router: Any = fastapi.APIRouter(prefix="/files", tags=["files"])

    def _translate_err(exc: Exception) -> Any:
        if isinstance(exc, (AppError, WorkspacePathError, PermissionError)):
            return http_exc(status_code=403, detail=str(exc))
        if isinstance(exc, FileNotFoundError):
            return http_exc(status_code=404, detail=str(exc))
        if isinstance(exc, (ValueError, NotADirectoryError, IsADirectoryError)):
            return http_exc(status_code=400, detail=str(exc))
        return exc

    async def read_file_endpoint(
        path: str, start_line: int = 1, end_line: int | None = None
    ) -> FileReadResponse:
        try:
            rel = _guard_path(path, config)
            res = file_ops.read_file(rel, start_line=start_line, end_line=end_line)
        except Exception as exc:
            err = _translate_err(exc)
            if err is exc:
                raise
            raise err from exc
        return FileReadResponse(
            path=res.path,
            content=res.content,
            total_lines=res.total_lines,
            truncated=res.truncated,
        )

    async def write_file_endpoint(req: FileWriteRequest) -> FileMutationResponse:
        try:
            rel = _guard_path(req.path, config)
            written = file_ops.write_file(rel, req.content, create_dirs=req.create_dirs)
        except Exception as exc:
            err = _translate_err(exc)
            if err is exc:
                raise
            raise err from exc
        return FileMutationResponse(path=rel, bytes_written=written, replacements=1)

    async def edit_file_endpoint(req: FileEditRequest) -> FileMutationResponse:
        try:
            rel = _guard_path(req.path, config)
            written, count = file_ops.edit_file(
                rel, req.old_text, req.new_text, replace_all=req.replace_all
            )
        except Exception as exc:
            err = _translate_err(exc)
            if err is exc:
                raise
            raise err from exc
        return FileMutationResponse(path=rel, bytes_written=written, replacements=count)

    async def list_files_endpoint(
        path: str = ".", recursive: bool = False, max_entries: int = 500
    ) -> list[FileEntry]:
        try:
            rel = _guard_path(path, config, allow_root=True)
            items = file_ops.list_dir(rel, recursive=recursive, max_entries=max_entries)
        except Exception as exc:
            err = _translate_err(exc)
            if err is exc:
                raise
            raise err from exc
        return [FileEntry(path=i.path, is_dir=i.is_dir, size=i.size) for i in items]

    async def search_files_endpoint(req: FileSearchRequest) -> list[FileSearchMatch]:
        try:
            rel = _guard_path(req.path, config, allow_root=True)
            hits = file_ops.search_files(
                req.pattern, path=rel, glob=req.glob, max_matches=req.max_matches
            )
        except Exception as exc:
            err = _translate_err(exc)
            if err is exc:
                raise
            raise err from exc
        return [FileSearchMatch(path=h.path, line=h.line, text=h.text) for h in hits]

    async def extract_doc_endpoint(req: DocExtractRequest) -> DocExtractResponse:
        try:
            rel = _guard_path(req.path, config)
            target = resolve_in_workspace(rel, config.workspace_root)
            doc = extract_document(
                target, max_chars=req.max_chars, workspace_root=config.workspace_root
            )
        except Exception as exc:
            err = _translate_err(exc)
            if err is exc:
                raise
            raise err from exc
        return DocExtractResponse(
            path=rel,
            format=doc.format,
            text=doc.text,
            pages_or_sheets=doc.pages_or_sheets,
            truncated=doc.truncated,
        )

    router.add_api_route(
        "", read_file_endpoint, methods=["GET"], response_model=FileReadResponse
    )
    router.add_api_route(
        "", write_file_endpoint, methods=["PUT"], response_model=FileMutationResponse
    )
    router.add_api_route(
        "", edit_file_endpoint, methods=["PATCH"], response_model=FileMutationResponse
    )
    router.add_api_route(
        "/list", list_files_endpoint, methods=["GET"], response_model=list[FileEntry]
    )
    router.add_api_route(
        "/search",
        search_files_endpoint,
        methods=["POST"],
        response_model=list[FileSearchMatch],
    )
    router.add_api_route(
        "/extract",
        extract_doc_endpoint,
        methods=["POST"],
        response_model=DocExtractResponse,
    )
    return router


__all__ = ["build_files_router"]
