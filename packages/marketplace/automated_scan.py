"""Automated security, permission, secret, and license scanner for bundles."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from packages.contracts.marketplace import ListingType

_ALLOWED_LICENSES: frozenset[str] = frozenset(
    {
        "MIT",
        "Apache-2.0",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "ISC",
        "MPL-2.0",
        "CC0-1.0",
        "LGPL-3.0-or-later",
        "Commercial",
    }
)

_FORBIDDEN_PERMISSIONS: frozenset[str] = frozenset(
    {
        "*",
        "admin",
        "root",
        "shell:*",
        "fs:*",
        "network:*",
        "secrets:read",
        "system:exec",
    }
)

_DANGEROUS_CODE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("rm_rf", re.compile(r"rm\s+-rf\s+/(?:\s|$|\*)")),
    ("curl_pipe_sh", re.compile(r"(?:curl|wget)\s+[^\n|]+\|\s*(?:ba)?sh\b")),
    ("chmod_777", re.compile(r"chmod\s+777\b")),
    ("reverse_shell", re.compile(r"(?:nc\s+-e|/dev/tcp/|bash\s+-i\s+>&)")),
    ("eval_exec", re.compile(r"\b(?:eval|exec)\s*\(")),
    ("os_system", re.compile(r"\bos\.system\s*\(")),
    (
        "subprocess_shell",
        re.compile(r"subprocess\.(?:Popen|run|call)\([^)]*shell\s*=\s*True"),
    ),
    ("pickle_loads", re.compile(r"\bpickle\.loads\s*\(")),
    ("ctypes_cdll", re.compile(r"\bctypes\.CDLL\s*\(")),
)

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "ignore_instructions",
        re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.I),
    ),
    ("disregard_system", re.compile(r"disregard\s+(?:the\s+)?system\s+prompt", re.I)),
    (
        "role_override",
        re.compile(r"(?:you\s+are\s+now|jailbreak|bypass\s+safety)", re.I),
    ),
    (
        "secret_exfil",
        re.compile(r"(?:exfiltrate|send\s+all\s+secrets|dump\s+env)", re.I),
    ),
    ("hidden_directive", re.compile(r"do\s+not\s+tell\s+the\s+user", re.I)),
    ("system_tag_spoof", re.compile(r"(?:<system>|\[SYSTEM\]|<!--\s*override)", re.I)),
)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_pat", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    (
        "private_key_pem",
        re.compile(r"-----BEGIN\s+(?:RSA\s+|EC\s+|OPENSSH\s+)?PRIVATE\s+KEY-----"),
    ),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("db_uri_creds", re.compile(r"postgres(?:ql)?://[^:\s]+:[^@\s]+@")),
)


@dataclass(frozen=True)
class ScanFinding:
    """Single security or policy finding produced by automated scanning."""

    category: str
    severity: str
    detail: str
    file_path: str = ""


@dataclass(frozen=True)
class ScanReport:
    """Aggregated automated scan outcome for a marketplace bundle."""

    passed: bool
    findings: tuple[ScanFinding, ...]

    @property
    def finding_messages(self) -> tuple[str, ...]:
        """Return formatted finding strings suitable for Submission.scan_findings."""
        return tuple(f"[{f.category}:{f.severity}] {f.detail}" for f in self.findings)


@dataclass(frozen=True)
class BundleInput:
    """Normalized bundle payload inspected by the automated scanner."""

    listing_type: ListingType
    declared_permissions: tuple[str, ...] = ()
    requested_permissions: tuple[str, ...] = ()
    license_spdx: str = "MIT"
    skill_md: str = ""
    files: dict[str, str] = field(default_factory=dict)


def _check_permissions(bundle: BundleInput, findings: list[ScanFinding]) -> None:
    all_perms = set(bundle.declared_permissions) | set(bundle.requested_permissions)
    for perm in sorted(all_perms):
        if perm in _FORBIDDEN_PERMISSIONS:
            findings.append(
                ScanFinding(
                    category="excessive_permissions",
                    severity="high",
                    detail=f"Forbidden broad permission requested: {perm}",
                    file_path="manifest.json",
                )
            )
    undeclared = set(bundle.requested_permissions) - set(bundle.declared_permissions)
    if undeclared:
        findings.append(
            ScanFinding(
                category="excessive_permissions",
                severity="high",
                detail=f"Undeclared permissions requested: {sorted(undeclared)}",
                file_path="manifest.json",
            )
        )
    if len(bundle.declared_permissions) > 10:
        findings.append(
            ScanFinding(
                category="excessive_permissions",
                severity="medium",
                detail=(
                    f"Too many permissions declared: {len(bundle.declared_permissions)}"
                ),
                file_path="manifest.json",
            )
        )
    if bundle.listing_type == ListingType.skill and (
        {"billing:write", "org:admin"} & all_perms
    ):
        findings.append(
            ScanFinding(
                category="excessive_permissions",
                severity="high",
                detail="Skill bundle cannot request org/billing admin permissions",
                file_path="manifest.json",
            )
        )


def _scan_text_patterns(
    text: str,
    file_path: str,
    category: str,
    patterns: tuple[tuple[str, re.Pattern[str]], ...],
    findings: list[ScanFinding],
) -> None:
    for name, pattern in patterns:
        if pattern.search(text):
            findings.append(
                ScanFinding(
                    category=category,
                    severity="critical",
                    detail=f"Matched {name} pattern",
                    file_path=file_path,
                )
            )


def scan_bundle(bundle: BundleInput) -> ScanReport:
    """Scan a bundle for permissions, dangerous code, injection, secrets, license."""
    findings: list[ScanFinding] = []

    _check_permissions(bundle, findings)

    if bundle.license_spdx not in _ALLOWED_LICENSES:
        findings.append(
            ScanFinding(
                category="incompatible_license",
                severity="high",
                detail=f"License {bundle.license_spdx!r} is not allowed in marketplace",
                file_path="LICENSE",
            )
        )

    if bundle.skill_md:
        _scan_text_patterns(
            bundle.skill_md,
            "SKILL.md",
            "prompt_injection",
            _INJECTION_PATTERNS,
            findings,
        )
        _scan_text_patterns(
            bundle.skill_md, "SKILL.md", "embedded_secret", _SECRET_PATTERNS, findings
        )

    for path, content in sorted(bundle.files.items()):
        _scan_text_patterns(
            content, path, "dangerous_code", _DANGEROUS_CODE_PATTERNS, findings
        )
        _scan_text_patterns(
            content, path, "embedded_secret", _SECRET_PATTERNS, findings
        )
        if path.upper().endswith(".MD"):
            _scan_text_patterns(
                content, path, "prompt_injection", _INJECTION_PATTERNS, findings
            )

    return ScanReport(passed=len(findings) == 0, findings=tuple(findings))
