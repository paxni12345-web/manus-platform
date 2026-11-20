"""Unit tests for FileRef workspace-relative path guards and upload/URL schemas.

Target: packages/contracts/files.py.
Constraints: Rejects absolute paths, '..' traversal, backslashes, and null bytes.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_file_id, new_task_id, utc_now
from packages.contracts.files import FileRef, SignedUrl, UploadRequest


@pytest.mark.parametrize(
    "valid_path",
    ["primes.txt", "reports/q1/summary.pdf", "notes/report..v2.md"],
)
def test_file_ref_accepts_workspace_relative_paths(valid_path: str) -> None:
    """Valid relative POSIX paths under /workspace are accepted."""
    ref = FileRef(
        id=new_file_id(),
        task_id=new_task_id(),
        path=valid_path,
        mime="text/plain",
        size=128,
        storage_key="tasks/123/out.txt",
        is_deliverable=True,
    )
    assert ref.path == valid_path


@pytest.mark.parametrize(
    "bad_path",
    [
        "",
        "   ",
        "/etc/passwd",
        "/workspace/out.txt",
        "../secret.txt",
        "sub/../../secret.txt",
        "sub/..",
        "./out.txt",
        "sub//out.txt",
        "sub\\out.txt",
        "out\x00.txt",
        "C:out.txt",
    ],
)
def test_file_ref_rejects_traversal_and_non_relative_paths(bad_path: str) -> None:
    """FileRef rejects leading '/', '..', backslashes, null bytes, and empty segs."""
    with pytest.raises(ValidationError):
        FileRef(
            id=new_file_id(),
            task_id=new_task_id(),
            path=bad_path,
            mime="text/plain",
            size=10,
            storage_key="tasks/123/bad",
        )


def test_upload_request_and_signed_url_validation() -> None:
    """UploadRequest rejects path separators; SignedUrl requires valid URL scheme."""
    req = UploadRequest(filename="sales.csv", mime="text/csv", size=1024)
    assert req.filename == "sales.csv"

    with pytest.raises(ValidationError):
        UploadRequest(filename="../sales.csv", mime="text/csv", size=1024)
    with pytest.raises(ValidationError):
        UploadRequest(filename="empty.csv", mime="text/csv", size=0)

    signed = SignedUrl(url="https://s3.example.com/file?sig=1", expires_at=utc_now())
    assert signed.url.startswith("https://")
    with pytest.raises(ValidationError):
        SignedUrl(url="ftp://example.com/file", expires_at=utc_now())
