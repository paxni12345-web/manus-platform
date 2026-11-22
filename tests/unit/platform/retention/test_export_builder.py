"""Unit tests for `packages.platform.retention.export_builder`."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import timedelta

from packages.contracts.common import utc_now
from packages.platform.retention.export_builder import (
    build_user_export,
    verify_export_signature,
)


def test_export_builder_isolates_user_data_and_signs_expiring_url() -> None:
    now = utc_now()
    archive = build_user_export(
        user_id="usr-1",
        records_by_category={
            "tasks": [
                {"id": "t1", "user_id": "usr-1", "title": "Mine"},
                {"id": "t2", "user_id": "usr-2", "title": "Other"},
            ]
        },
        signing_secret="export-secret",
        ttl_seconds=600,
        now=now,
    )
    with zipfile.ZipFile(io.BytesIO(archive.archive_bytes), "r") as zf:
        tasks = json.loads(zf.read("tasks.json").decode("utf-8"))
    assert len(tasks) == 1
    assert tasks[0]["id"] == "t1"

    key_part, query = archive.signed_url.split("?", 1)
    artifact_key = key_part.split("exports.manus.local/", 1)[1]
    params = dict(item.split("=", 1) for item in query.split("&"))
    assert (
        verify_export_signature(
            user_id="usr-1",
            artifact_key=artifact_key,
            exp=int(params["exp"]),
            sig=params["sig"],
            secret="export-secret",
            now=now + timedelta(seconds=60),
        )
        is True
    )
    assert (
        verify_export_signature(
            user_id="usr-1",
            artifact_key=artifact_key,
            exp=int(params["exp"]),
            sig=params["sig"],
            secret="export-secret",
            now=now + timedelta(seconds=700),
        )
        is False
    )
