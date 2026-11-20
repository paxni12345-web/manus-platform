"""Export a task's metadata, event log, and files into a debug .zip archive.

Callers: Support/engineering debugging CLI (`python -m scripts.export_events`).
Constraints: Validates workspace zip member paths against traversal and redacts secrets.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import os
import sys
import zipfile
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from packages.contracts.files import validate_workspace_relative_path
from scripts.record_cassette import scrub_secrets


def _dumps(data: Any, *, indent: int | None = 2) -> str:
    return json.dumps(data, indent=indent, ensure_ascii=False, default=str)


def _safe_zip_member(rel_path: str) -> str:
    return f"workspace/{validate_workspace_relative_path(rel_path)}"


def build_debug_archive(
    output_path: Path,
    *,
    task_data: Mapping[str, Any],
    events: Sequence[Mapping[str, Any]],
    files: Sequence[Mapping[str, Any]] = (),
    file_blobs: Mapping[str, bytes] | None = None,
    redact: bool = True,
) -> Path:
    """Create a compressed debug .zip bundle with manifest, events, files, and blobs."""
    ordered = sorted((dict(e) for e in events), key=lambda e: int(e.get("seq", 0)))
    file_rows = [dict(f) for f in files]
    p_task = scrub_secrets(dict(task_data)) if redact else dict(task_data)
    p_events = scrub_secrets(ordered) if redact else ordered
    p_files = scrub_secrets(file_rows) if redact else file_rows

    written_blobs: list[str] = []
    skipped_blobs: list[dict[str, str]] = []
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(output_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("task.json", f"{_dumps(p_task)}\n")
        zf.writestr("events.json", f"{_dumps(p_events)}\n")
        lines = "\n".join(_dumps(item, indent=None) for item in p_events)
        zf.writestr("events.jsonl", f"{lines}\n" if lines else "")
        zf.writestr("files.json", f"{_dumps(p_files)}\n")

        for raw_rel, blob in sorted((file_blobs or {}).items()):
            try:
                member = _safe_zip_member(raw_rel)
            except ValueError as exc:
                skipped_blobs.append({"path": raw_rel, "reason": str(exc)})
                continue
            zf.writestr(member, blob)
            written_blobs.append(member)

        manifest = {
            "version": 1,
            "task_id": p_task.get("id"),
            "exported_at": datetime.now(UTC).isoformat(),
            "redacted": redact,
            "event_count": len(p_events),
            "file_record_count": len(p_files),
            "blob_count": len(written_blobs),
            "blobs": written_blobs,
            "skipped_blobs": skipped_blobs,
        }
        zf.writestr("manifest.json", f"{_dumps(manifest)}\n")
    return output_path


def _load_local_blobs(
    files: Sequence[Mapping[str, Any]], blobs_dir: Path | None
) -> dict[str, bytes]:
    if blobs_dir is None or not blobs_dir.is_dir():
        return {}
    out: dict[str, bytes] = {}
    for row in files:
        rel, key = str(row.get("path", "")), str(row.get("storage_key", ""))
        for candidate in (blobs_dir / key, blobs_dir / rel):
            if candidate.is_file():
                out[rel] = candidate.read_bytes()
                break
    return out


async def export_task_from_db(
    task_id: str,
    output_path: Path,
    *,
    database_url: str,
    blobs_dir: Path | None = None,
    redact: bool = True,
) -> Path:
    """Query task, events, and file metadata from DB and write the debug .zip bundle."""
    sqla_async = importlib.import_module("sqlalchemy.ext.asyncio")
    task_repo_cls = importlib.import_module(
        "packages.db.repositories.task_repo"
    ).TaskRepository
    event_repo_cls = importlib.import_module(
        "packages.db.repositories.event_repo"
    ).EventRepository
    file_repo_cls = importlib.import_module(
        "packages.db.repositories.file_repo"
    ).FileRepository

    engine = sqla_async.create_async_engine(database_url)
    session_factory = sqla_async.async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            task = await task_repo_cls(session).get(task_id)
            if task is None:
                raise LookupError(f"Task {task_id!r} not found")
            ev_repo = event_repo_cls(session)
            events: list[dict[str, Any]] = []
            cursor = 0
            while True:
                batch = await ev_repo.list_since(task_id, since_seq=cursor, limit=500)
                if not batch:
                    break
                events.extend(
                    {
                        "id": e.id,
                        "task_id": e.task_id,
                        "seq": e.seq,
                        "type": e.type,
                        "ts": e.created_at,
                        "payload": e.payload,
                    }
                    for e in batch
                )
                cursor = int(batch[-1].seq)
                if len(batch) < 500:
                    break
            file_rows = await file_repo_cls(session).list_by_task(
                task_id, latest_only=False
            )
            f_keys = (
                "id task_id path version mime size storage_key "
                "sha256 is_deliverable created_at"
            ).split()
            files = [{k: getattr(fm, k) for k in f_keys} for fm in file_rows]
            t_keys = (
                "id user_id title prompt mode status budget_usd budget_max_steps "
                "budget_max_seconds spent_usd sandbox_id created_at finished_at"
            ).split()
            task_data = {k: getattr(task, k) for k in t_keys}
    finally:
        await engine.dispose()

    return build_debug_archive(
        output_path,
        task_data=task_data,
        events=events,
        files=files,
        file_blobs=_load_local_blobs(files, blobs_dir),
        redact=redact,
    )


def _resolve_database_url(explicit_url: str | None) -> str:
    if explicit_url and explicit_url.strip():
        return explicit_url.strip()
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    return str(importlib.import_module("packages.config").get_settings().database.url)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for exporting task debug archives."""
    p = argparse.ArgumentParser(
        description="Export task events and deliverables to zip."
    )
    p.add_argument("--task-id", required=True)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--database-url", default=None)
    p.add_argument("--blobs-dir", type=Path, default=None)
    p.add_argument("--no-redact", action="store_true")
    args = p.parse_args(list(argv) if argv is not None else None)
    out_path = args.out or Path(f"debug_{args.task_id}.zip")
    try:
        db_url = _resolve_database_url(args.database_url)
        written = asyncio.run(
            export_task_from_db(
                args.task_id,
                out_path,
                database_url=db_url,
                blobs_dir=args.blobs_dir,
                redact=not args.no_redact,
            )
        )
    except Exception as exc:
        print(f"error: export failed: {exc}", file=sys.stderr)
        return 1
    print(f"exported debug archive -> {written} ({written.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
