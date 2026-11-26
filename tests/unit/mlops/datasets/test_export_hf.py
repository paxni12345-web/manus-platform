"""Unit tests for private-by-default Hugging Face dataset export."""

from __future__ import annotations

import pytest

from packages.mlops.datasets.export_hf import (
    HfExportConfig,
    PublicUploadBlockedError,
    export_hf_dataset,
)


def test_public_upload_blocked_unless_explicitly_enabled() -> None:
    rows = ({"prompt": "hi", "response": "hello"},)

    with pytest.raises(PublicUploadBlockedError):
        export_hf_dataset(
            rows,
            config=HfExportConfig(repo_id="public-user/ds", private=False),
        )

    private_res = export_hf_dataset(
        rows,
        config=HfExportConfig(repo_id="internal-org/ds-v1"),
    )
    assert private_res.private is True
    assert private_res.row_count == 1

    explicit_public = export_hf_dataset(
        rows,
        config=HfExportConfig(
            repo_id="public-org/ds", private=False, allow_public=True
        ),
    )
    assert explicit_public.private is False
