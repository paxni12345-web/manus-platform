"""Background worker executing PDPA export/deletion and TTL retention jobs.

Callers: apps.worker.main and retention_worker unit tests.
Constraints: Enforces legal hold via PdpaService and records completion.
"""

from __future__ import annotations

from typing import Any

from packages.db.repositories.retention_repo import RetentionRepository
from packages.platform.retention.legal_hold import LegalHoldError
from packages.platform.retention.pdpa import PdpaService


class RetentionWorker:
    """Executes queued PDPA export and deletion jobs."""

    def __init__(self, pdpa: PdpaService) -> None:
        self._pdpa = pdpa

    async def process_job(self, *, session: Any, job_id: str) -> str:
        """Execute a single queued RetentionJobModel and return final status."""
        repo = RetentionRepository(session)
        job = await repo.get(job_id)
        if job is None:
            return "not_found"

        try:
            if job.kind == "export":
                archive = await self._pdpa.export_user_data(job.owner_id)
                artifact_key = f"exports/{job.owner_id}/{job.id}.zip"
                await repo.complete_job(
                    job.id, status="completed", artifact_key=artifact_key
                )
                return f"completed:{len(archive.archive_bytes)}"
            if job.kind == "delete":
                await self._pdpa.delete_user_data(job.owner_id)
                await repo.complete_job(job.id, status="completed")
                return "completed"
        except LegalHoldError:
            await repo.complete_job(job.id, status="failed")
            return "failed"

        await repo.complete_job(job.id, status="failed")
        return "failed"


__all__ = ["RetentionWorker"]
