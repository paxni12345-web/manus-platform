"""Unit tests for `packages.platform.retention.pdpa`."""

from __future__ import annotations

import pytest

from packages.platform.retention.legal_hold import LegalHoldError, LegalHoldRegistry
from packages.platform.retention.pdpa import PdpaService


@pytest.mark.asyncio
async def test_pdpa_service_export_and_hard_delete_with_hold_guard() -> None:
    holds = LegalHoldRegistry()

    async def _fetch(uid: str) -> dict[str, list[dict[str, object]]]:
        return {"profile": [{"user_id": uid, "locale": "th"}]}

    async def _del(uid: str) -> int:
        return 3

    svc = PdpaService(
        legal_holds=holds,
        signing_secret="pdpa-secret",
        fetch_user_data=_fetch,
        delete_db_user_data=_del,
        delete_storage_objects=_del,
        delete_embeddings=_del,
        anonymize_audit_records=_del,
    )
    archive = await svc.export_user_data("usr-1")
    assert len(archive.archive_bytes) > 0

    report = await svc.delete_user_data("usr-1")
    assert report.db_rows_deleted == 3
    assert report.embeddings_deleted == 3

    holds.place_hold("usr-2", reason="hold")
    with pytest.raises(LegalHoldError):
        await svc.delete_user_data("usr-2")
