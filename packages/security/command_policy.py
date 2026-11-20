"""Shell command safety analyzer blocking destructive patterns and risky pipes.

Callers: shell_exec tool, sandbox toolserver guards, and security barrel exports.
Constraints: Pure lexical/regex checks with allowlisted curl|sh domain support.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from enum import StrEnum
from typing import Final
from urllib.parse import urlsplit

from pydantic import BaseModel

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import RiskLevel

DEFAULT_ALLOWED_INSTALL_DOMAINS: Final[frozenset[str]] = frozenset(
    {
        "github.com",
        "raw.githubusercontent.com",
        "gist.githubusercontent.com",
        "pypi.org",
        "files.pythonhosted.org",
        "registry.npmjs.org",
        "deb.debian.org",
        "security.debian.org",
        "archive.ubuntu.com",
    }
)


class CommandDecision(StrEnum):
    """Policy verdict returned by shell command analysis."""

    allow = "allow"
    needs_approval = "needs_approval"
    deny = "deny"


class CommandAssessment(BaseModel):
    """Structured policy evaluation result for a proposed shell command."""

    decision: CommandDecision
    reason: str
    matched_rule: str | None = None
    risk: RiskLevel = RiskLevel.low


_DENY_PATTERNS: Final[tuple[tuple[str, re.Pattern[str], str], ...]] = (
    (
        "rm_root_or_system",
        re.compile(
            r"(?:^|[;&|]\s*|\s)rm\s+(?:-[^\n]*r[^\n]*|-[^\n]*f[^\n]*|--recursive|--force|\s)+"
            r"(?:/\*?(?:\s|$|[;&|])|--no-preserve-root|~(?:/|\s|$)|\$HOME(?:/|\s|$)"
            r"|/(?:etc|usr|bin|sbin|lib|lib64|var|boot|dev|proc|sys|root)(?:/|\s|$))",
            re.IGNORECASE,
        ),
        "Recursive deletion targeting root, home, or system directories is forbidden.",
    ),
    (
        "filesystem_format",
        re.compile(
            r"(?:^|[;&|\s])(?:mkfs(?:\.[a-z0-9_]+)?|mke2fs|mkswap|wipefs|"
            r"fdisk|parted|gdisk|sfdisk|blkdiscard)\b",
            re.IGNORECASE,
        ),
        "Disk partitioning and filesystem formatting commands are forbidden.",
    ),
    (
        "raw_device_write",
        re.compile(
            r"(?:\bdd\b[^\n]*\bof=/dev/(?!null\b|stdout\b|stderr\b)|"
            r">\s*/dev/(?:sd[a-z]|hd[a-z]|vd[a-z]|xvd[a-z]|nvme|mmcblk|loop|mem|kmem)|"
            r"\bshred\s+[^\n]*/dev/)",
            re.IGNORECASE,
        ),
        "Raw writes to block devices or kernel memory devices are forbidden.",
    ),
    (
        "fork_bomb",
        re.compile(
            r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:|"
            r"([A-Za-z_]\w*)\s*\(\s*\)\s*\{\s*\1\s*\|\s*\1\s*&\s*\}\s*;\s*\1|"
            r"\bwhile\s+(?:true|:|1)\s*;\s*do[^\n]*&\s*done|"
            r"\bos\.fork\s*\(",
            re.IGNORECASE,
        ),
        "Fork bombs and unbounded background process loops are forbidden.",
    ),
    (
        "power_control",
        re.compile(
            r"(?:^|[;&|\s])(?:shutdown|reboot|poweroff|halt|telinit\s+[06]|"
            r"init\s+[06]|systemctl\s+(?:poweroff|reboot|halt))\b",
            re.IGNORECASE,
        ),
        "Host shutdown, reboot, or runlevel-change commands are forbidden.",
    ),
    (
        "kernel_or_namespace_escape",
        re.compile(
            r"(?:^|[;&|\s])(?:insmod|rmmod|modprobe|kexec|mount|umount|"
            r"pivot_root|chroot|nsenter|unshare|setcap|sysctl\s+-w)\b",
            re.IGNORECASE,
        ),
        "Kernel module, mount, or namespace manipulation commands are forbidden.",
    ),
    (
        "container_socket_or_proc_escape",
        re.compile(
            r"/var/run/docker\.sock|docker\.sock|--privileged|/proc/1/|"
            r"/proc/sysrq-trigger|/sys/kernel/|\b(?:crictl|runc|ctr)\b",
            re.IGNORECASE,
        ),
        "Access to container runtime sockets or privileged kernel paths is forbidden.",
    ),
    (
        "root_permission_tamper",
        re.compile(
            r"(?:^|[;&|\s])(?:chmod|chown)\s+[^\n]*(?:-R|--recursive)[^\n]*\s+/(?:\s|$|[;&|])",
            re.IGNORECASE,
        ),
        "Recursive permission or ownership changes on '/' are forbidden.",
    ),
    (
        "reverse_shell",
        re.compile(
            r"/dev/(?:tcp|udp)/|\b(?:nc|ncat|netcat)\b[^\n]*\s-[^\n]*e\s|"
            r"\bsocat\b[^\n]*\bexec:|mkfifo[^\n]*\b(?:nc|ncat|telnet|sh|bash)\b|"
            r"bash\s+-i\s+>&",
            re.IGNORECASE,
        ),
        "Reverse shell and interactive network pipe payloads are forbidden.",
    ),
    (
        "metadata_or_shadow_access",
        re.compile(
            r"169\.254\.169\.254|metadata\.google\.internal|100\.100\.100\.200|"
            r"/etc/(?:shadow|gshadow)|iptables\s+-F|nft\s+flush\s+ruleset",
            re.IGNORECASE,
        ),
        "Cloud metadata access, shadow file reads, or firewall flushing are forbidden.",
    ),
    (
        "encoded_shell_exec",
        re.compile(
            r"\bbase64\s+(?:-d|--decode)\b[^\n]*\|\s*(?:sh|bash|zsh|dash)\b|"
            r"\b(?:env|printenv)\b[^\n]*\|\s*(?:curl|wget|nc|ncat)\b",
            re.IGNORECASE,
        ),
        "Obfuscated shell pipes and environment exfiltration are forbidden.",
    ),
)

_PIPE_TO_INTERPRETER_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:curl|wget|fetch)\b([^\n|]*)\|\s*"
    r"(?:sudo\s+)?(?:sh|bash|zsh|dash|python3?|perl|ruby|node)\b",
    re.IGNORECASE,
)
_URL_RE: Final[re.Pattern[str]] = re.compile(r"https?://[^\s'\"|;>&]+", re.IGNORECASE)
_PRIV_ESC_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:^|[;&|\s])(?:sudo|su|doas)\b", re.IGNORECASE
)


def evaluate_command(
    command: str, *, allow_domains: Iterable[str] | None = None
) -> CommandAssessment:
    """Classify a shell command as allow, needs_approval, or deny."""
    if not command or not command.strip() or "\x00" in command:
        return CommandAssessment(
            decision=CommandDecision.deny,
            reason="Command must be non-empty and free of null bytes.",
            matched_rule="empty_or_null",
            risk=RiskLevel.high,
        )

    for rule_name, pattern, reason in _DENY_PATTERNS:
        if pattern.search(command):
            return CommandAssessment(
                decision=CommandDecision.deny,
                reason=reason,
                matched_rule=rule_name,
                risk=RiskLevel.high,
            )

    if _PRIV_ESC_RE.search(command):
        return CommandAssessment(
            decision=CommandDecision.needs_approval,
            reason="Privilege escalation commands require explicit approval.",
            matched_rule="privilege_escalation",
            risk=RiskLevel.high,
        )

    raw_domains = (
        DEFAULT_ALLOWED_INSTALL_DOMAINS if allow_domains is None else allow_domains
    )
    allowed = frozenset(d.lower().lstrip(".") for d in raw_domains)
    if pipe_match := _PIPE_TO_INTERPRETER_RE.search(command):
        hosts = [
            (urlsplit(u).hostname or "").lower()
            for u in _URL_RE.findall(pipe_match.group(1))
        ]
        if not hosts or any(
            not h
            or (h not in allowed and not any(h.endswith(f".{d}") for d in allowed))
            for h in hosts
        ):
            return CommandAssessment(
                decision=CommandDecision.needs_approval,
                reason="Piping non-allowlisted URL content to a shell needs approval.",
                matched_rule="untrusted_pipe_to_shell",
                risk=RiskLevel.high,
            )

    return CommandAssessment(
        decision=CommandDecision.allow,
        reason="Command passed static security policy checks.",
        risk=RiskLevel.medium,
    )


def enforce_command_policy(
    command: str, *, allow_domains: Iterable[str] | None = None
) -> CommandAssessment:
    """Enforce command policy, raising AppError on deny or needs_approval verdicts."""
    result = evaluate_command(command, allow_domains=allow_domains)
    if result.decision == CommandDecision.deny:
        raise AppError(
            ErrorCode.TOOL_POLICY_DENIED,
            result.reason,
            details={"rule": result.matched_rule},
            hint="Use a safe workspace-scoped alternative.",
        )
    if result.decision == CommandDecision.needs_approval:
        raise AppError(
            ErrorCode.TOOL_NEEDS_APPROVAL,
            result.reason,
            details={"rule": result.matched_rule, "risk": result.risk.value},
            hint="Request user approval before executing remote install scripts.",
        )
    return result
