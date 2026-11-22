"""API service coordinating PDPA/GDPR export and deletion requests.

Callers: apps.api.routers.privacy and privacy_service tests.
Constraints: Enforces legal hold and explicit confirmation before scheduling delete.
"""

from __future__ import annotations

from typing import Any

from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.retention_job import RetentionJobModel
from packages.db.repositories.retention_repo import RetentionRepository
from packages.platform.retention.legal_hold import LegalHoldError, LegalHoldRegistry
from packages.platform.retention.pdpa import PdpaService


class PrivacyService:
    """Coordinates user PDPA export and deletion retention jobs."""

    def __init__(
        self,
        *,
        legal_holds: LegalHoldRegistry | None = None,
        pdpa_service: PdpaService | None = None,
    ) -> None:
        self._legal_holds = legal_holds or LegalHoldRegistry()
        self._pdpa = pdpa_service

    async def request_export(self, *, session: Any, user_id: str) -> RetentionJobModel:
        """Create an asynchronous data export retention job for user_id."""
        repo = RetentionRepository(session)
        return await repo.create_job(kind="export", owner_type="user", owner_id=user_id)

    async def request_deletion(
        self,
        *,
        session: Any,
        user_id: str,
        confirmed: bool,
    ) -> RetentionJobModel:
        """Create a data deletion job after verifying confirmation and legal hold."""
        if not confirmed:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Explicit re-auth confirmation is required for account deletion",
            )
        try:
            self._legal_holds.assert_not_held(user_id)
        except LegalHoldError as exc:
            raise AppError(ErrorCode.AUTH_FORBIDDEN, str(exc)) from exc

        repo = RetentionRepository(session)
        return await repo.create_job(kind="delete", owner_type="user", owner_id=user_id)

    async def list_requests(
        self, *, session: Any, user_id: str
    ) -> list[RetentionJobModel]:
        """List export and deletion requests for user_id."""
        repo = RetentionRepository(session)
        return await repo.list_by_owner("user", user_id)


__all__ = ["PrivacyService"]
