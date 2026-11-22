"""Integration test: PDPA user data export and deletion across DB/S3/vectors."""

from __future__ import annotations

import pytest

from packages.platform.retention import LegalHoldError, LegalHoldRegistry, PdpaService


@pytest.mark.integration
async def test_pdpa_export_delete_and_legal_hold_enforcement() -> None:
    deleted_targets: list[str] = []

    async def _fetch(uid: str) -> dict[str, list[dict[str, str]]]:
        return {"tasks": [{"id": "t1", "user_id": uid}]}

    async def _del_db(uid: str) -> int:
        deleted_targets.append(f"db:{uid}")
        return 1

    async def _del_s3(uid: str) -> int:
        deleted_targets.append(f"s3:{uid}")
        return 2

    async def _del_vec(uid: str) -> int:
        deleted_targets.append(f"vec:{uid}")
        return 3

    holds = LegalHoldRegistry()
    svc = PdpaService(
        legal_holds=holds,
        signing_secret="pdpa-test-secret",
        fetch_user_data=_fetch,
        delete_db_user_data=_del_db,
        delete_storage_objects=_del_s3,
        delete_embeddings=_del_vec,
    )

    archive = await svc.export_user_data("u1")
    assert archive.signed_url
    assert len(archive.archive_bytes) > 0

    report = await svc.delete_user_data("u1")
    assert report.db_rows_deleted == 1
    assert deleted_targets == ["db:u1", "s3:u1", "vec:u1"]

    holds.place_hold("u2", reason="litigation")
    with pytest.raises(LegalHoldError):
        await svc.delete_user_data("u2")
