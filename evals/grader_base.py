"""Grader protocol, result schema, registry, and shared workspace path/text helpers.

Callers: evals/graders/*, evals/runner.py, evals/report.py, and unit tests.
Constraints: Pure Pydantic + stdlib + pypdf/openpyxl helpers; <250 LOC; zero network.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field


class GradeResult(BaseModel):
    """Normalized outcome emitted by one grader run against a task result."""

    model_config = ConfigDict(frozen=True)

    grader_type: str
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    notes: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


GraderResult = GradeResult


class EvalTargetContext(BaseModel):
    """Execution snapshot passed to graders for post-run verification."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    task_id: str
    workspace_dir: Path
    final_summary: str = ""
    events: tuple[dict[str, Any], ...] = ()
    tool_calls: tuple[dict[str, Any], ...] = ()
    spent_usd: float = 0.0
    max_cost_usd: float = 1.0
    steps: int = 0
    elapsed_seconds: float = 0.0
    status: str = "done"
    repo_root: Path = Field(default_factory=Path.cwd)
    extra: dict[str, Any] = Field(default_factory=dict)


class EvalTaskSpec(BaseModel):
    """Validated schema representing one `evals/tasks/T*.yaml` benchmark task."""

    id: str
    title: str
    category: str
    mode: str = "fast"
    prompt: str
    attachments: list[str] = Field(default_factory=list)
    fixtures: dict[str, Any] = Field(default_factory=dict)
    budget: dict[str, Any] = Field(default_factory=dict)
    max_cost_usd: float = 1.0
    timeout_s: float = 300.0
    graders: list[dict[str, Any]] = Field(default_factory=list)
    assertions: list[str] = Field(default_factory=list)


@runtime_checkable
class Grader(Protocol):
    """Protocol implemented by all modular evaluation graders."""

    grader_type: str

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Evaluate one assertion spec against the target task context."""


class GraderRegistry:
    """Thread-safe name -> Grader registry executing spec lists sequentially."""

    def __init__(self) -> None:
        self._graders: dict[str, Grader] = {}

    def register(self, grader: Grader, *, override: bool = True) -> Grader:
        """Register a grader instance under its `grader_type` key."""
        key = grader.grader_type
        if not override and key in self._graders:
            raise ValueError(f"Duplicate grader_type {key!r}")
        self._graders[key] = grader
        return grader

    def get(self, grader_type: str) -> Grader:
        """Look up a registered grader by name or raise KeyError."""
        if grader_type not in self._graders:
            raise KeyError(f"Unknown grader_type {grader_type!r}")
        return self._graders[grader_type]

    def types(self) -> tuple[str, ...]:
        """Return sorted tuple of registered grader type names."""
        return tuple(sorted(self._graders))

    async def grade_spec(
        self, ctx: EvalTargetContext, spec: Mapping[str, Any]
    ) -> GradeResult:
        """Execute a single `{type, params}` spec dictionary."""
        gtype = str(spec.get("type", "")).strip()
        params = spec.get("params") or {}
        if gtype not in self._graders:
            return GradeResult(
                grader_type=gtype or "unknown",
                passed=False,
                score=0.0,
                notes=f"Unregistered grader type {gtype!r}",
            )
        return await self._graders[gtype].grade(ctx, params)

    async def grade_all(
        self, ctx: EvalTargetContext, specs: Sequence[Mapping[str, Any]]
    ) -> list[GradeResult]:
        """Execute every grader spec in order and return all GradeResults."""
        return [await self.grade_spec(ctx, spec) for spec in specs]


def resolve_workspace_path(workspace_dir: Path, raw_path: str) -> Path:
    """Resolve a relative or `/workspace/`-prefixed path safely inside workspace_dir."""
    rel = raw_path.strip()
    if rel.startswith("/workspace/"):
        rel = rel.removeprefix("/workspace/")
    elif rel == "/workspace":
        rel = "."
    rel = rel.lstrip("/")
    root = workspace_dir.resolve()
    candidate = (root / rel).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError(f"Path {raw_path!r} escapes workspace {root}")
    return candidate


def resolve_fixture_path(ctx: EvalTargetContext, raw_path: str) -> Path:
    """Resolve a repo fixture path via `ctx.repo_root`, falling back to workspace."""
    p = Path(raw_path)
    if p.is_absolute():
        return p
    repo_candidate = (ctx.repo_root / p).resolve()
    if repo_candidate.exists():
        return repo_candidate
    return resolve_workspace_path(ctx.workspace_dir, raw_path)


def read_pdf_text(path: Path) -> str:
    """Extract concatenated page text from a PDF file via pypdf."""
    pypdf = importlib.import_module("pypdf")
    reader = pypdf.PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _read_office_or_text(path: Path) -> str:
    suf = path.suffix.lower()
    if suf == ".pdf":
        return read_pdf_text(path)
    if suf == ".xlsx":
        openpyxl = importlib.import_module("openpyxl")
        wb = openpyxl.load_workbook(path, data_only=False)
        lines: list[str] = []
        for sheet in wb.worksheets:
            lines.append(f"[sheet:{sheet.title}]")
            for row in sheet.iter_rows(values_only=True):
                vals = [str(v) if v is not None else "" for v in row]
                if any(vals):
                    lines.append("\t".join(vals))
        return "\n".join(lines)
    if suf == ".docx":
        docx = importlib.import_module("docx")
        doc = docx.Document(str(path))
        return "\n".join(p.text for p in doc.paragraphs if p.text)
    return path.read_text(encoding="utf-8", errors="replace")


def extract_target_text(
    ctx: EvalTargetContext, params: Mapping[str, Any]
) -> tuple[str, str | None]:
    """Read target text from a workspace file or named runtime field (`target`)."""
    raw_path = params.get("path")
    target = params.get("target")
    if isinstance(raw_path, str) and raw_path.strip():
        resolved = resolve_workspace_path(ctx.workspace_dir, raw_path)
        if not resolved.is_file():
            return "", f"File not found: {raw_path}"
        return _read_office_or_text(resolved), None

    tname = str(target or "").strip()
    if not tname or tname == "final_summary":
        return ctx.final_summary, None
    if tname == "events":
        return json.dumps(list(ctx.events), ensure_ascii=False), None
    if tname == "tool_calls":
        return json.dumps(list(ctx.tool_calls), ensure_ascii=False), None
    if tname == "screenshot":
        val = ctx.extra.get("screenshot")
        if val is not None:
            return str(val), None
        for png in sorted(ctx.workspace_dir.rglob("*.png")):
            return f"screenshot:{png.name} ({png.stat().st_size} bytes)", None
        return "", "No screenshot artifact or extra['screenshot'] available"

    resolved = resolve_workspace_path(ctx.workspace_dir, tname)
    if resolved.is_file():
        return _read_office_or_text(resolved), None
    if tname in ctx.extra:
        return str(ctx.extra[tname]), None
    return "", f"Target not found: {tname}"


_BUILTIN_GRADERS: tuple[tuple[str, str], ...] = (
    ("file_exists", "FileExistsGrader"),
    ("contains_text", "ContainsTextGrader"),
    ("cost_check", "CostCheckGrader"),
    ("csv_check", "CsvCheckGrader"),
    ("pptx_check", "PptxCheckGrader"),
    ("pdf_check", "PdfCheckGrader"),
    ("web_check", "WebCheckGrader"),
    ("llm_judge", "LlmJudgeGrader"),
)


def create_default_grader_registry(llm_client: Any = None) -> GraderRegistry:
    """Instantiate a GraderRegistry populated with all 8 standard graders."""
    reg = GraderRegistry()
    for mod_name, cls_name in _BUILTIN_GRADERS:
        cls = getattr(importlib.import_module(f"evals.graders.{mod_name}"), cls_name)
        reg.register(cls(llm_client=llm_client) if mod_name == "llm_judge" else cls())
    return reg
