"""Detect and clean up orphaned sandboxes unknown to the database (dry-run default).

Callers: Scheduled reaper cron, ops CLI (`python -m scripts.cleanup_sandboxes`), tests.
Constraints: Strictly dry-run by default; requires explicit --apply to delete instances.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import os
import sys
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from packages.contracts.sandbox import SandboxInfo, SandboxStatus


@dataclass(frozen=True, slots=True)
class OrphanSandbox:
    """Metadata describing one provider sandbox absent from active DB records."""

    sandbox_id: str
    external_id: str
    provider: str
    task_id: str
    status: str
    created_at: str
    reason: str = "absent_from_active_db"


@dataclass(frozen=True, slots=True)
class CleanupReport:
    """Summary returned after scanning or deleting orphaned sandboxes."""

    provider: str
    dry_run: bool
    scanned_provider_count: int
    known_db_count: int
    orphans: list[OrphanSandbox]
    deleted_ids: list[str]
    failed: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        """Convert this cleanup report into a JSON-serializable dictionary."""
        return {
            **asdict(self),
            "orphan_count": len(self.orphans),
            "orphans": [asdict(item) for item in self.orphans],
        }


def find_orphan_sandboxes(
    provider_sandboxes: Sequence[SandboxInfo],
    known_db_external_ids: AbstractSet[str],
    *,
    known_db_ids: AbstractSet[str] = frozenset(),
    min_age_seconds: int = 0,
    now: datetime | None = None,
) -> list[SandboxInfo]:
    """Identify provider sandboxes missing from active database tracking records."""
    ref_now = now or datetime.now(UTC)
    orphans: list[SandboxInfo] = []
    for sb in provider_sandboxes:
        if sb.external_id in known_db_external_ids or sb.id in known_db_ids:
            continue
        if min_age_seconds > 0:
            created = (
                sb.created_at
                if sb.created_at.tzinfo
                else sb.created_at.replace(tzinfo=UTC)
            )
            if (ref_now - created).total_seconds() < min_age_seconds:
                continue
        orphans.append(sb)
    return orphans


async def cleanup_orphan_sandboxes(
    provider: Any,
    known_db_external_ids: AbstractSet[str],
    *,
    known_db_ids: AbstractSet[str] = frozenset(),
    dry_run: bool = True,
    min_age_seconds: int = 0,
    now: datetime | None = None,
    provider_name: str | None = None,
) -> CleanupReport:
    """List provider sandboxes and delete DB-unknown orphans only when dry_run=False."""
    listed: list[SandboxInfo] = list(await provider.list())
    orphan_infos = find_orphan_sandboxes(
        listed,
        known_db_external_ids,
        known_db_ids=known_db_ids,
        min_age_seconds=min_age_seconds,
        now=now,
    )
    orphans = [
        OrphanSandbox(
            sandbox_id=sb.id,
            external_id=sb.external_id,
            provider=sb.provider,
            task_id=sb.task_id,
            status=str(
                sb.status.value if isinstance(sb.status, SandboxStatus) else sb.status
            ),
            created_at=sb.created_at.isoformat(),
        )
        for sb in orphan_infos
    ]
    deleted_ids: list[str] = []
    failed: dict[str, str] = {}
    if not dry_run:
        for sb in orphan_infos:
            try:
                await provider.delete(sb.id)
                deleted_ids.append(sb.id)
            except Exception as exc:
                failed[sb.id] = str(exc)

    resolved_name = provider_name or (listed[0].provider if listed else "unknown")
    return CleanupReport(
        provider=resolved_name,
        dry_run=dry_run,
        scanned_provider_count=len(listed),
        known_db_count=len(set(known_db_external_ids) | set(known_db_ids)),
        orphans=orphans,
        deleted_ids=deleted_ids,
        failed=failed,
    )


async def load_known_sandbox_ids_db(
    database_url: str, *, provider_name: str | None = None
) -> tuple[set[str], set[str]]:
    """Load non-deleted sandbox (id, external_id) sets from the database."""
    sqla = importlib.import_module("sqlalchemy")
    sqla_async = importlib.import_module("sqlalchemy.ext.asyncio")
    model = importlib.import_module("packages.db.models").SandboxModel

    engine = sqla_async.create_async_engine(database_url)
    session_factory = sqla_async.async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            stmt = sqla.select(model.id, model.external_id).where(
                model.status != SandboxStatus.deleted.value
            )
            if provider_name:
                stmt = stmt.where(model.provider == provider_name)
            rows = (await session.execute(stmt)).all()
    finally:
        await engine.dispose()
    return ({str(r[0]) for r in rows if r[0]}, {str(r[1]) for r in rows if r[1]})


def _build_provider(provider_name: str) -> Any:
    providers: Mapping[str, tuple[str, str]] = {
        "docker": ("packages.sandbox.providers.docker", "DockerSandboxProvider"),
        "e2b": ("packages.sandbox.providers.e2b", "E2BSandboxProvider"),
        "fly": ("packages.sandbox.providers.fly", "FlySandboxProvider"),
        "fake": ("packages.sandbox.providers.fake", "FakeSandboxProvider"),
    }
    mod_path, cls_name = providers[provider_name]
    return getattr(importlib.import_module(mod_path), cls_name)()


def _resolve_database_url(explicit_url: str | None) -> str:
    if explicit_url and explicit_url.strip():
        return explicit_url.strip()
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    return str(importlib.import_module("packages.config").get_settings().database.url)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for orphaned sandbox detection and cleanup."""
    p = argparse.ArgumentParser(
        description="Clean up DB-unknown sandboxes (dry-run default)."
    )
    p.add_argument(
        "--provider", choices=("docker", "e2b", "fly", "fake"), default="docker"
    )
    p.add_argument("--database-url", default=None)
    p.add_argument("--min-age-seconds", type=int, default=0)
    p.add_argument("--dry-run", action="store_true", default=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(list(argv) if argv is not None else None)
    try:
        db_url = _resolve_database_url(args.database_url)
        provider = _build_provider(args.provider)
        known_ids, known_ext = asyncio.run(
            load_known_sandbox_ids_db(db_url, provider_name=args.provider)
        )
        report = asyncio.run(
            cleanup_orphan_sandboxes(
                provider,
                known_ext,
                known_db_ids=known_ids,
                dry_run=not args.apply,
                min_age_seconds=args.min_age_seconds,
                provider_name=args.provider,
            )
        )
    except Exception as exc:
        print(f"error: sandbox cleanup failed: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        mode = "DRY-RUN" if report.dry_run else "APPLIED"
        n_orph, n_del = len(report.orphans), len(report.deleted_ids)
        print(f"[{mode}] provider={report.provider} orphans={n_orph} deleted={n_del}")
        for o in report.orphans:
            print(f"  - {o.sandbox_id} (external_id={o.external_id})")
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
