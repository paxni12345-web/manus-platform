"""Tests for sandbox disk quota enforcement."""

from __future__ import annotations

import pytest

from packages.sandbox.ext2.security.disk_quota import (
    DiskQuotaError,
    DiskQuotaLimits,
    SandboxDiskQuota,
)


def test_exceeding_disk_quota_raises_clear_error() -> None:
    quota = SandboxDiskQuota(
        DiskQuotaLimits(max_total_bytes=1_000, max_files=2, max_file_bytes=800)
    )
    quota.write_file("a.txt", 600)

    with pytest.raises(DiskQuotaError, match="Disk quota exceeded"):
        quota.write_file("b.txt", 500)

    with pytest.raises(DiskQuotaError, match="max_file_bytes"):
        quota.write_file("huge.bin", 900)

    # State remains consistent after rejected writes.
    assert quota.used_bytes == 600
    assert quota.file_count == 1
