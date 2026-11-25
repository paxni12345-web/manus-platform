"""Summarize denied seccomp/syscall audit logs and flag suspicious behavior."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

HIGH_RISK_SYSCALLS = frozenset(
    {
        "ptrace",
        "kexec_load",
        "init_module",
        "finit_module",
        "mount",
        "umount2",
        "chroot",
        "pivot_root",
        "bpf",
        "keyctl",
    }
)


@dataclass(frozen=True, slots=True)
class DeniedSyscallEvent:
    """Single denied syscall recorded by seccomp."""

    sandbox_id: str
    syscall: str
    process_name: str


@dataclass(frozen=True, slots=True)
class SyscallSummaryReport:
    """Aggregated denied syscall counts and suspicious behavior findings."""

    sandbox_id: str
    total_denied: int
    counts_by_syscall: dict[str, int]
    suspicious_syscalls: tuple[str, ...]
    is_suspicious: bool


def summarize_denied_syscalls(
    sandbox_id: str,
    events: list[DeniedSyscallEvent],
    *,
    burst_threshold: int = 10,
) -> SyscallSummaryReport:
    """Aggregate denied syscalls for a sandbox and report suspicious patterns."""
    relevant = [e for e in events if e.sandbox_id == sandbox_id]
    counts = Counter(e.syscall for e in relevant)
    suspicious = sorted(
        sc
        for sc, cnt in counts.items()
        if sc in HIGH_RISK_SYSCALLS or cnt >= burst_threshold
    )
    return SyscallSummaryReport(
        sandbox_id=sandbox_id,
        total_denied=len(relevant),
        counts_by_syscall=dict(counts),
        suspicious_syscalls=tuple(suspicious),
        is_suspicious=bool(suspicious),
    )
