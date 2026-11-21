"""Unit tests for packages/docgen/convert.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from packages.docgen.convert import convert_document


class _FakeProc:
    def __init__(self, returncode: int = 0, *, timeout: bool = False) -> None:
        self.returncode = returncode
        self._timeout = timeout
        self.killed = False

    def communicate(self, timeout: int | None = None) -> tuple[bytes, bytes]:
        if self._timeout and not self.killed:
            raise subprocess.TimeoutExpired(cmd="libreoffice", timeout=timeout or 1)
        return b"", b""

    def kill(self) -> None:
        self.killed = True


def test_convert_document_success_and_timeout_kills_process(tmp_path: Path) -> None:
    src = tmp_path / "notes.docx"
    src.write_bytes(b"PK-DOCX")

    def ok_popen(_cmd: list[str], **_kwargs: Any) -> _FakeProc:
        (tmp_path / "notes.pdf").write_bytes(b"%PDF-1.4")
        return _FakeProc(returncode=0)

    res = convert_document(src, "pdf", popen_factory=ok_popen)  # type: ignore[arg-type]
    assert res.ok is True
    assert res.output_path == tmp_path / "notes.pdf"

    proc_ref: list[_FakeProc] = []

    def slow_popen(_cmd: list[str], **_kwargs: Any) -> _FakeProc:
        p = _FakeProc(timeout=True)
        proc_ref.append(p)
        return p

    res_to = convert_document(src, "pdf", timeout_s=1, popen_factory=slow_popen)  # type: ignore[arg-type]
    assert res_to.ok is False
    assert res_to.timed_out is True
    assert proc_ref[0].killed is True
