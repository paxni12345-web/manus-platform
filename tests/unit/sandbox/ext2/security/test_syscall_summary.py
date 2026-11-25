"""Tests for denied syscall summarization."""

from __future__ import annotations

from packages.sandbox.ext2.security.syscall_summary import (
    DeniedSyscallEvent,
    summarize_denied_syscalls,
)


def test_suspicious_syscalls_are_reported() -> None:
    events = [
        DeniedSyscallEvent("sbx-1", "ptrace", "probe"),
        DeniedSyscallEvent("sbx-1", "openat", "ls"),
        DeniedSyscallEvent("sbx-2", "mount", "other"),
    ]
    report = summarize_denied_syscalls("sbx-1", events)
    assert report.total_denied == 2
    assert report.is_suspicious is True
    assert report.suspicious_syscalls == ("ptrace",)
