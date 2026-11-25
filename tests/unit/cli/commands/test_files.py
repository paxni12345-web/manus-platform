"""Unit tests for apps/cli/commands/files.py CLI subcommands."""

from __future__ import annotations

import argparse
import json
from io import StringIO
from pathlib import Path

import httpx
import pytest
import respx

from apps.cli.commands.config import CliConfig
from apps.cli.commands.files import handle_get, handle_ls, register_parser


@respx.mock
def test_files_cli_ls_and_get_writes_to_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = "https://api.cli.test"
    monkeypatch.setattr(
        "apps.cli.commands.files.load_config", lambda: CliConfig(api_url=base)
    )
    monkeypatch.setattr(
        "apps.cli.commands.files.resolve_auth_token", lambda: "tok-test"
    )

    respx.get(f"{base}/v1/tasks/t1/files").mock(
        return_value=httpx.Response(
            200, json={"files": [{"id": "f1", "filename": "report.csv"}]}
        )
    )
    respx.get(f"{base}/v1/files/f1").mock(
        return_value=httpx.Response(200, content=b"col1,col2\n1,2\n")
    )

    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    register_parser(sub)

    out_ls = StringIO()
    assert (
        handle_ls(
            parser.parse_args(["files", "ls", "t1", "--deliverables-only"]), out_ls
        )
        == 0
    )
    assert json.loads(out_ls.getvalue())["files"][0]["id"] == "f1"

    dest = tmp_path / "nested" / "report.csv"
    out_get = StringIO()
    assert (
        handle_get(parser.parse_args(["files", "get", "f1", "-o", str(dest)]), out_get)
        == 0
    )
    assert dest.read_bytes() == b"col1,col2\n1,2\n"
    assert "Downloaded f1" in out_get.getvalue()
