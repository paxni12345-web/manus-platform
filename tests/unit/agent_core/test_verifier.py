"""Unit tests for DeliverableVerifier structural checks and deep Judge review."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from packages.agent_core.deliverables import DeliverableKind
from packages.agent_core.verifier import DeliverableVerifier, inspect_deliverable_file
from packages.contracts.llm import (
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    Usage,
)
from packages.contracts.task import TaskMode


class _FakeJudgeLLM:
    def __init__(self, verdict_text: str) -> None:
        self.verdict_text = verdict_text
        self.requests: list[LLMRequest] = []

    async def chat(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(
            content=[TextBlock(text=self.verdict_text)],
            stop_reason=StopReason.end_turn,
            usage=Usage(tokens_in=50, tokens_out=10),
            model=request.model,
        )


def test_catches_empty_missing_and_malformed_deliverables(tmp_workspace: Path) -> None:
    """Verifier catches 0-byte, blank text, missing, malformed formats, secrets, TBD."""
    (tmp_workspace / "empty.txt").write_bytes(b"")
    (tmp_workspace / "blank.md").write_text("   \n\t ", encoding="utf-8")
    (tmp_workspace / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp_workspace / "bad.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
    (tmp_workspace / "bad.csv").write_text("a,b\n1\n", encoding="utf-8")
    (tmp_workspace / "bad.pdf").write_bytes(b"not a pdf header")
    (tmp_workspace / "bad.png").write_bytes(b"NOTPNG")
    (tmp_workspace / "leak.md").write_text(
        "key=sk-1234567890abcdef1234567890abcdef\nTBD section\n", encoding="utf-8"
    )
    (tmp_workspace / "good.json").write_text('{"status": "ok"}\n', encoding="utf-8")

    verifier = DeliverableVerifier()
    report = verifier.verify_files(
        [
            "empty.txt",
            "blank.md",
            "missing.md",
            "bad.json",
            "bad.py",
            "bad.csv",
            "bad.pdf",
            "bad.png",
            "leak.md",
            "good.json",
        ],
        tmp_workspace,
    )

    assert report.passed is False
    assert report.verdict == "FAIL"
    by_path = {c.path: c for c in report.checks}
    assert by_path["empty.txt"].issues[0].code == "empty_file"
    assert by_path["blank.md"].issues[0].code == "empty_file"
    assert by_path["missing.md"].issues[0].code == "missing_file"
    assert by_path["bad.json"].issues[0].code == "invalid_format"
    assert by_path["bad.py"].issues[0].code == "invalid_format"
    assert by_path["bad.csv"].issues[0].code == "invalid_format"
    assert by_path["bad.pdf"].issues[0].code == "invalid_format"
    assert by_path["bad.png"].issues[0].code == "invalid_format"
    leak_codes = {i.code for i in by_path["leak.md"].issues}
    assert {"secret_leak", "placeholder_found"} <= leak_codes
    assert by_path["good.json"].ok is True
    assert by_path["good.json"].kind == DeliverableKind.data
    assert "Verification FAIL" in report.to_llm_feedback()


def test_inspect_rejects_invalid_utf8_and_traversal(tmp_workspace: Path) -> None:
    """Structural check catches invalid UTF-8 bytes and workspace path traversal."""
    (tmp_workspace / "bad.md").write_bytes(b"\xff\xfe\xfd")
    res_utf = inspect_deliverable_file("bad.md", tmp_workspace)
    assert res_utf.ok is False
    assert res_utf.issues[0].code == "invalid_utf8"

    res_trav = inspect_deliverable_file("../escape.md", tmp_workspace)
    assert res_trav.ok is False
    assert res_trav.issues[0].code == "invalid_path"


async def test_fast_mode_skips_unless_forced_and_deep_invokes_judge(
    tmp_workspace: Path,
) -> None:
    """Fast mode skips verifier; deep mode loads verifier.md and invokes Judge LLM."""
    (tmp_workspace / "report.md").write_text("# Results\n\nAll tests passed.\n")
    judge_pass = _FakeJudgeLLM("PASS\nDeliverable completely answers the prompt.")
    v = DeliverableVerifier(llm_client=judge_pass)

    skipped = await v.verify(
        mode=TaskMode.fast,
        prompt="Summarize results",
        summary="Done",
        deliverables=["report.md"],
        workspace_root=tmp_workspace,
    )
    assert skipped.verdict == "SKIPPED"
    assert skipped.passed is True
    assert judge_pass.requests == []

    passed = await v.verify(
        mode=TaskMode.deep,
        prompt="Summarize results",
        summary="Done",
        deliverables=["report.md"],
        workspace_root=tmp_workspace,
        screenshot_refs=["screenshots/home.png"],
    )
    assert passed.verdict == "PASS"
    assert passed.passed is True
    assert len(judge_pass.requests) == 1
    req = judge_pass.requests[0]
    assert "PASS" in req.system and "FAIL" in req.system
    assert req.messages[0].role == LLMRole.user
    assert len(req.messages[0].content) == 2

    judge_fail = _FakeJudgeLLM("FAIL\nMissing benchmark table.")
    v_fail = DeliverableVerifier(llm_client=judge_fail)
    failed = await v_fail.verify(
        mode=TaskMode.fast,
        prompt="Include benchmark table",
        summary="Summary only",
        deliverables=["report.md"],
        workspace_root=tmp_workspace,
        force=True,
    )
    assert failed.verdict == "FAIL"
    assert failed.passed is False
    assert any(i.code == "judge_rejected" for i in failed.issues)
    assert "Missing benchmark table" in failed.to_llm_feedback()
