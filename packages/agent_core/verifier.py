"""Deliverable verification gate (structural file checks + deep Judge LLM review).

Callers: Deep-mode task completion pipeline, finish flow, and unit tests.
Constraints: Uses prompts/verifier.md and ModelRole.judge; catches empty/bad files.
"""

from __future__ import annotations

import ast
import csv
import io
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal, Protocol, runtime_checkable

import packages.agent_core.deliverables as _dl
import packages.contracts.llm as _llm
from packages.agent_core.modes import get_mode_policy
from packages.agent_core.prompt_builder import load_prompt_template
from packages.config.model_catalog import ModelRole
from packages.config.settings import LLMSettings
from packages.contracts.errors import AppError
from packages.contracts.files import FileRef
from packages.contracts.task import TaskMode
from packages.security.path_guard import resolve_in_workspace
from packages.security.secret_scrubber import scrub_secrets

type _Refs = Sequence[FileRef | str]
type _Kind = _dl.DeliverableKind
_PH_RE: Final = re.compile(r"\b(?:TODO|TBD|FIXME|lorem\s+ipsum)\b", re.I)
_TEXT_EXTS: Final = frozenset("md txt csv tsv json py ts js html css svg".split())
_ZIP, _JP = b"PK\x03\x04", b"\xff\xd8\xff"
_MAGIC: Final[dict[str, tuple[bytes, str]]] = {
    ".pdf": (b"%PDF-", "Invalid PDF header"),
    ".xlsx": (_ZIP, "Corrupted OOXML archive"),
    ".docx": (_ZIP, "Corrupted OOXML archive"),
    ".pptx": (_ZIP, "Corrupted OOXML archive"),
    ".png": (b"\x89PNG\r\n\x1a\n", "Invalid PNG signature"),
    ".jpg": (_JP, "Invalid JPEG header"),
    ".jpeg": (_JP, "Invalid JPEG header"),
}


@runtime_checkable
class VerifierLLMPort(Protocol):
    """Structural async LLM client protocol for Judge model verification."""

    async def chat(
        self, request: _llm.LLMRequest, **kwargs: Any
    ) -> _llm.LLMResponse: ...


@dataclass(frozen=True, slots=True)
class VerificationIssue:
    """Single detected verification defect with file path and remediation note."""

    path: str
    code: str
    message: str
    severity: Literal["error", "warning"] = "error"


@dataclass(frozen=True, slots=True)
class FileVerificationResult:
    """Structural inspection summary for one deliverable file."""

    path: str
    kind: _Kind
    ok: bool
    size: int = 0
    preview: str = ""
    issues: tuple[VerificationIssue, ...] = ()


@dataclass(frozen=True, slots=True)
class VerificationReport:
    """Final PASS / FAIL / SKIPPED verification verdict and feedback."""

    verdict: Literal["PASS", "FAIL", "SKIPPED"]
    passed: bool
    checks: tuple[FileVerificationResult, ...] = ()
    issues: tuple[VerificationIssue, ...] = ()
    judge_feedback: str = ""

    def to_llm_feedback(self) -> str:
        """Render concise verification feedback telling the agent what to fix."""
        if self.passed:
            return f"Verification {self.verdict}."
        lines = [f"Verification {self.verdict}: fix deliverables:"]
        lines.extend(f"- [{i.code}] {i.path}: {i.message}" for i in self.issues)
        if self.judge_feedback:
            lines.append(f"Judge notes: {self.judge_feedback}")
        return "\n".join(lines)


def _iss(rel: str, code: str, msg: str) -> VerificationIssue:
    return VerificationIssue(rel, code, msg)


def _fail(p: str, k: _Kind, code: str, msg: str) -> FileVerificationResult:
    return FileVerificationResult(p, k, False, 0, "", (_iss(p, code, msg),))


def _check_text_structure(rel: str, ext: str, text: str) -> list[VerificationIssue]:
    if not text.strip():
        return [_iss(rel, "empty_file", "Text deliverable is blank")]
    try:
        if ext == ".json":
            json.loads(text)
        elif ext == ".py":
            ast.parse(text, filename=rel)
    except (json.JSONDecodeError, SyntaxError) as exc:
        return [_iss(rel, "invalid_format", f"Malformed {ext}: {exc}")]
    if ext in {".csv", ".tsv"}:
        d = "\t" if ext == ".tsv" else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=d))
        hdr = rows[0] if rows else []
        bad = any(len(r) != len(hdr) for r in rows[1:50] if r)
        if not any(c.strip() for c in hdr) or bad:
            return [_iss(rel, "invalid_format", "Invalid CSV/TSV columns")]
    bad_svg = ext == ".svg" and "<svg" not in text.lower()
    if bad_svg or (ext == ".html" and "<" not in text):
        return [_iss(rel, "invalid_format", f"Malformed {ext} markup")]
    return []


def inspect_deliverable_file(
    raw_path: str, workspace_root: Path, *, reject_placeholders: bool = True
) -> FileVerificationResult:
    """Validate file existence, non-empty size, format structure, and secret safety."""
    try:
        rel = _dl.normalize_deliverable_path(raw_path, workspace_root=workspace_root)
        target = resolve_in_workspace(rel, workspace_root)
    except AppError as exc:
        return _fail(raw_path, _dl.DeliverableKind.other, "invalid_path", exc.message)
    kind, _ = _dl.classify_deliverable(rel)
    if not target.is_file():
        return _fail(rel, kind, "missing_file", "Deliverable does not exist")
    if len(raw := target.read_bytes()) == 0:
        return _fail(rel, kind, "empty_file", "Deliverable is empty (0 bytes)")

    ext, issues, preview = Path(rel).suffix.lower(), [], ""
    if (sig := _MAGIC.get(ext)) is not None and not raw.startswith(sig[0]):
        issues.append(_iss(rel, "invalid_format", sig[1]))
    if ext.lstrip(".") in _TEXT_EXTS:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            issues.append(_iss(rel, "invalid_utf8", f"Non-UTF-8 text: {exc}"))
        else:
            preview = text[:800]
            issues.extend(_check_text_structure(rel, ext, text))
            if scrub_secrets(text) != text:
                issues.append(_iss(rel, "secret_leak", "Possible credential detected"))
            if reject_placeholders and (m := _PH_RE.search(text)):
                msg = f"Placeholder {m.group(0)!r}"
                issues.append(_iss(rel, "placeholder_found", msg))
    res_ok = not issues
    return FileVerificationResult(rel, kind, res_ok, len(raw), preview, tuple(issues))


def _parse_verdict(raw_text: str) -> tuple[bool, str]:
    clean = raw_text.strip()
    up = clean.upper()
    if "FAIL" in up.splitlines()[:3] or up.startswith("FAIL"):
        return False, clean
    return ("PASS" in up, clean or "Judge did not return PASS.")


class DeliverableVerifier:
    """Performs structural checks and deep-mode Judge LLM review via verifier.md."""

    def __init__(
        self,
        *,
        llm_client: VerifierLLMPort | None = None,
        settings: LLMSettings | None = None,
        reject_placeholders: bool = True,
    ) -> None:
        self._llm, self._settings = llm_client, settings
        self._ph = reject_placeholders

    def verify_files(self, paths: _Refs, workspace_root: Path) -> VerificationReport:
        """Run deterministic structural verification over workspace deliverables."""
        raw = [e.path if isinstance(e, FileRef) else e for e in paths]
        ph = self._ph
        checks = tuple(
            inspect_deliverable_file(p, workspace_root, reject_placeholders=ph)
            for p in raw
        )
        issues = tuple(i for c in checks for i in c.issues)
        ok = not any(i.severity == "error" for i in issues)
        ver: Literal["PASS", "FAIL"] = "PASS" if ok else "FAIL"
        return VerificationReport(ver, ok, checks, issues)

    async def verify(
        self,
        *,
        mode: TaskMode | str,
        prompt: str,
        summary: str,
        deliverables: _Refs,
        workspace_root: Path,
        screenshot_refs: Sequence[str] = (),
        force: bool = False,
    ) -> VerificationReport:
        """Verify deliverables per mode policy; invoke Judge model in deep mode."""
        policy = get_mode_policy(mode)
        if not policy.enable_verifier and not force:
            return VerificationReport("SKIPPED", True)
        st = self.verify_files(deliverables, workspace_root)
        if not st.passed or self._llm is None:
            return st

        body = [f"User goal: {prompt}", f"Agent summary: {summary}", "Files:"]
        for c in st.checks:
            body.append(f"- {c.path} ({c.kind.value}, {c.size} B)\n{c.preview[:400]}")
        imgs = [
            _llm.ImageBlock(media_type="image/png", data_or_ref=s)
            for s in screenshot_refs
        ]
        blocks: list[_llm.ContentBlock] = [_llm.TextBlock(text="\n".join(body)), *imgs]
        msg = _llm.LLMMessage(role=_llm.LLMRole.user, content=blocks)
        mdl = policy.model_for_role(ModelRole.judge, settings=self._settings)
        sys_p = load_prompt_template("verifier")
        req = _llm.LLMRequest(
            model=mdl, system=sys_p, messages=[msg], max_tokens=1024, temperature=0.0
        )
        resp = await self._llm.chat(req)
        txt = "".join(b.text for b in resp.content if isinstance(b, _llm.TextBlock))
        ok, fb = _parse_verdict(txt)
        iss = st.issues + (() if ok else (_iss("summary", "judge_rejected", fb),))
        ver: Literal["PASS", "FAIL"] = "PASS" if ok else "FAIL"
        return VerificationReport(ver, ok, st.checks, iss, fb)


__all__ = (
    "DeliverableVerifier FileVerificationResult VerificationIssue "
    "VerificationReport VerifierLLMPort inspect_deliverable_file"
).split()
