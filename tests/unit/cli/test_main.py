"""Unit tests for apps/cli/main.py entrypoint, flags, JSON output, and dev guard."""

from __future__ import annotations

import json
from io import StringIO
from pathlib import Path
from typing import Any

import pytest

from apps.cli.main import build_parser, check_dev_mode_guard, main


def test_build_parser_parses_cli_flags(tmp_path: Path) -> None:
    ns = build_parser().parse_args(
        [
            "run",
            "hello world",
            "--mode",
            "deep",
            "--budget",
            "2.50",
            "--max-steps",
            "12",
            "--workspace",
            str(tmp_path),
            "--json",
            "--no-color",
        ]
    )
    assert ns.args == ["run", "hello world"]
    assert ns.mode == "deep"
    assert str(ns.budget) == "2.50"
    assert ns.max_steps == 12
    assert ns.workspace == tmp_path
    assert ns.json_output is True
    assert ns.no_color is True


def test_check_dev_mode_guard_blocks_prod_and_staging(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(PermissionError, match="forbidden"):
        check_dev_mode_guard(app_env="production", dev_bypass=True)
    with pytest.raises(PermissionError, match="forbidden"):
        check_dev_mode_guard(app_env="staging", dev_bypass=True)

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_SINGLE_USER_BYPASS", "1")
    with pytest.raises(PermissionError, match="forbidden"):
        check_dev_mode_guard()

    check_dev_mode_guard(app_env="production", dev_bypass=False)
    check_dev_mode_guard(app_env="development", dev_bypass=True)


def test_main_writes_primes_deliverable_in_workspace(tmp_path: Path) -> None:
    buf = StringIO()
    code = main(
        ["run", "List primes to primes.txt", "-w", str(tmp_path), "--no-color"],
        stream=buf,
    )
    assert code == 0
    primes = tmp_path / "primes.txt"
    assert primes.exists()
    assert "2, 3, 5" in primes.read_text(encoding="utf-8")
    assert "task_done" in buf.getvalue()


def test_main_json_output_and_script_and_guard_exit_code(tmp_path: Path) -> None:
    json_buf = StringIO()
    rc = main(["-p", "Quick check", "--json", "-w", str(tmp_path)], stream=json_buf)
    assert rc == 0
    data: dict[str, Any] = json.loads(json_buf.getvalue().strip())
    assert data["status"] == "done"
    assert data["steps_executed"] >= 1
    assert any(ev["type"] == "task_done" for ev in data["events"])

    script_file = tmp_path / "script.yaml"
    script_file.write_text(
        "model: claude-sonnet-4-6\nresponses:\n  - Scripted reply finished.\n",
        encoding="utf-8",
    )
    s_buf = StringIO()
    rc2 = main(
        ["-p", "go", "-s", str(script_file), "-w", str(tmp_path), "--no-color"],
        stream=s_buf,
    )
    assert rc2 == 0
    assert "Scripted reply finished." in s_buf.getvalue()

    err_buf = StringIO()
    rc3 = main(["run", "hi", "--app-env", "production", "--dev-bypass"], stream=err_buf)
    assert rc3 == 2
    assert "forbidden" in err_buf.getvalue()
