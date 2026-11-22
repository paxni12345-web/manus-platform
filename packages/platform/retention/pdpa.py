"""PDPA/GDPR export, hard deletion, and consent withdrawal orchestration.

Callers: API privacy_service and retention_worker.
Constraints: Enforces legal hold; wipes DB/storage/embeddings and anonymizes audit.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from packages.platform.retention.anonymizer import anonymize_record
from packages.platform.retention.export_builder import ExportArchive, build_user_export
from packages.platform.retention.legal_hold import LegalHoldRegistry

FetchUserDataFn = Callable[[str], Awaitable[dict[str, list[dict[str, Any]]]]]
DeleteTargetFn = Callable[[str], Awaitable[int]]


@dataclass(frozen=True, slots=True)
class PdpaDeletionReport:
    """Summary of hard-deleted user records across DB, storage, and vectors."""

    user_id: str
    db_rows_deleted: int
    storage_objects_deleted: int
    embeddings_deleted: int
    audit_records_anonymized: int


class PdpaService:
    """Coordinates PDPA/GDPR data portability exports and right-to-erasure."""

    def __init__(
        self,
        *,
        legal_holds: LegalHoldRegistry,
        signing_secret: str,
        fetch_user_data: FetchUserDataFn | None = None,
        delete_db_user_data: DeleteTargetFn | None = None,
        delete_storage_objects: DeleteTargetFn | None = None,
        delete_embeddings: DeleteTargetFn | None = None,
        anonymize_audit_records: Callable[[str], Awaitable[int]] | None = None,
    ) -> None:
        self._legal_holds = legal_holds
        self._signing_secret = signing_secret
        self._fetch_user_data = fetch_user_data
        self._delete_db = delete_db_user_data
        self._delete_storage = delete_storage_objects
        self._delete_embeddings = delete_embeddings
        self._anonymize_audit = anonymize_audit_records

    async def export_user_data(self, user_id: str) -> ExportArchive:
        """Build a signed zip archive containing all user-owned records."""
        data = await self._fetch_user_data(user_id) if self._fetch_user_data else {}
        return build_user_export(
            user_id=user_id,
            records_by_category=data,
            signing_secret=self._signing_secret,
        )

    async def delete_user_data(self, user_id: str) -> PdpaDeletionReport:
        """Hard-delete user data across DB, object storage, and embeddings."""
        self._legal_holds.assert_not_held(user_id)
        db_deleted = await self._delete_db(user_id) if self._delete_db else 0
        s3_deleted = await self._delete_storage(user_id) if self._delete_storage else 0
        vec_deleted = (
            await self._delete_embeddings(user_id) if self._delete_embeddings else 0
        )
        anon_count = (
            await self._anonymize_audit(user_id) if self._anonymize_audit else 0
        )
        return PdpaDeletionReport(
            user_id=user_id,
            db_rows_deleted=db_deleted,
            storage_objects_deleted=s3_deleted,
            embeddings_deleted=vec_deleted,
            audit_records_anonymized=anon_count,
        )

    @staticmethod
    def anonymize_retained(record: dict[str, Any]) -> dict[str, Any]:
        """Anonymize a retained financial/audit record."""
        return anonymize_record(record)


__all__ = ["PdpaDeletionReport", "PdpaService"]
