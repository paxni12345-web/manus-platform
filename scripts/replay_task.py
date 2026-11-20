"""Replay stored task events from the database or a JSONL file in the terminal.

Callers: Operator debugging CLI (`python -m scripts.replay_task --task-id ...`).
Constraints: Paginates DB EventRepository cleanly; imports render module dynamically.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Any, TextIO

from packages.contracts.events.union import AnyEvent, parse_event


def load_events_from_file(path: Path) -> list[dict[str, Any]]:
    """Load event dicts from a JSON array file or newline-delimited JSONL file."""
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if text.startswith("["):
        data = json.loads(text)
        if not isinstance(data, list):
            raise ValueError(f"Expected JSON array in {path}")
        return [dict(item) for item in data]
    return [dict(json.loads(line)) for line in text.splitlines() if line.strip()]


def parse_replay_events(raw_events: Sequence[Mapping[str, Any]]) -> list[AnyEvent]:
    """Validate and order raw event records by ascending sequence number."""
    return sorted((parse_event(item) for item in raw_events), key=lambda ev: ev.seq)


async def fetch_task_events_db(
    task_id: str, database_url: str, *, since_seq: int = 0, batch_size: int = 500
) -> list[dict[str, Any]]:
    """Query ordered EventModel rows for task_id from PostgreSQL or SQLite."""
    sqla_async = importlib.import_module("sqlalchemy.ext.asyncio")
    repo_mod = importlib.import_module("packages.db.repositories.event_repo")

    engine = sqla_async.create_async_engine(database_url)
    session_factory = sqla_async.async_sessionmaker(engine, expire_on_commit=False)
    collected: list[dict[str, Any]] = []
    cursor_seq = since_seq
    try:
        async with session_factory() as session:
            repo = repo_mod.EventRepository(session)
            while True:
                rows = await repo.list_since(
                    task_id, since_seq=cursor_seq, limit=batch_size
                )
                if not rows:
                    break
                collected.extend(
                    {
                        "id": r.id,
                        "task_id": r.task_id,
                        "seq": r.seq,
                        "type": r.type,
                        "ts": r.created_at,
                        "payload": r.payload,
                    }
                    for r in rows
                )
                cursor_seq = int(rows[-1].seq)
                if len(rows) < batch_size:
                    break
    finally:
        await engine.dispose()
    return collected


def _resolve_database_url(explicit_url: str | None) -> str:
    if explicit_url and explicit_url.strip():
        return explicit_url.strip()
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    return str(importlib.import_module("packages.config").get_settings().database.url)


def _delay_s(
    prev_ts: datetime | None, cur_ts: datetime, speed: float, max_s: float
) -> float:
    if prev_ts is None or speed <= 0.0:
        return 0.0
    return min(max(0.0, (cur_ts - prev_ts).total_seconds()) / speed, max_s)


def _render_via_cli(
    events: Sequence[AnyEvent],
    *,
    stream: TextIO,
    speed: float,
    max_delay_s: float,
    use_color: bool | None,
) -> None:
    def _fallback_write(ev: AnyEvent) -> None:
        stream.write(f"#{ev.seq} [{ev.type}] {ev.payload.model_dump(mode='json')}\n")

    try:
        render_mod = importlib.import_module("apps.cli.render")
        renderer: Any = render_mod.TerminalEventRenderer(
            stream=stream, use_color=use_color
        )
        render_fn: Callable[[AnyEvent], Any] = renderer.render
        flush_fn: Callable[[], Any] = renderer.flush
    except Exception:
        render_fn = _fallback_write
        flush_fn = stream.flush

    prev_ts: datetime | None = None
    for event in events:
        delay = _delay_s(prev_ts, event.ts, speed, max_delay_s)
        if delay > 0.0:
            time.sleep(delay)
        render_fn(event)
        prev_ts = event.ts
    flush_fn()


def replay_events(
    raw_events: Sequence[Mapping[str, Any]],
    *,
    stream: TextIO | None = None,
    speed: float = 0.0,
    max_delay_s: float = 2.0,
    json_output: bool = False,
    use_color: bool | None = None,
) -> int:
    """Render replayed events cleanly to stream and return total count rendered."""
    target = sys.stdout if stream is None else stream
    events = parse_replay_events(raw_events)
    if json_output:
        for ev in events:
            target.write(ev.model_dump_json() + "\n")
        target.flush()
        return len(events)

    _render_via_cli(
        events, stream=target, speed=speed, max_delay_s=max_delay_s, use_color=use_color
    )
    return len(events)


def replay_to_str(
    raw_events: Sequence[Mapping[str, Any]], *, json_output: bool = False
) -> str:
    """Replay events into a plain UTF-8 string buffer for scripting and tests."""
    buf = StringIO()
    replay_events(
        raw_events, stream=buf, speed=0.0, json_output=json_output, use_color=False
    )
    return buf.getvalue()


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Replay task events from DB or JSON/JSONL.")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--task-id", help="Task ULID to fetch and replay from DB.")
    src.add_argument("--from-file", type=Path, help="Offline JSON/JSONL events file.")
    p.add_argument("--database-url", default=None, help="Override DATABASE_URL.")
    p.add_argument("--since-seq", type=int, default=0)
    p.add_argument("--speed", type=float, default=0.0)
    p.add_argument("--max-delay", type=float, default=2.0)
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-color", action="store_true")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for replaying stored task events."""
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        if args.from_file is not None:
            raw_events = [
                e
                for e in load_events_from_file(args.from_file)
                if int(e.get("seq", 0)) > args.since_seq
            ]
        else:
            db_url = _resolve_database_url(args.database_url)
            raw_events = asyncio.run(
                fetch_task_events_db(args.task_id, db_url, since_seq=args.since_seq)
            )
        count = replay_events(
            raw_events,
            speed=args.speed,
            max_delay_s=args.max_delay,
            json_output=args.json,
            use_color=False if args.no_color else None,
        )
    except Exception as exc:
        print(f"error: failed to replay events: {exc}", file=sys.stderr)
        return 1
    if count == 0:
        print("no events found", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
