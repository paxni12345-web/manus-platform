"""Unit tests for apps/cli/commands/tasks.py CLI subcommands."""

from __future__ import annotations

import argparse
import json
from io import StringIO

import httpx
import pytest
import respx

from apps.cli.commands.config import CliConfig
from apps.cli.commands.tasks import (
    handle_cancel,
    handle_get,
    handle_list,
    handle_watch,
    register_parser,
)


@respx.mock
def test_tasks_cli_list_get_cancel_and_watch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = "https://api.cli.test"
    monkeypatch.setattr(
        "apps.cli.commands.tasks.load_config", lambda: CliConfig(api_url=base)
    )
    monkeypatch.setattr(
        "apps.cli.commands.tasks.resolve_auth_token", lambda: "tok-test"
    )

    respx.get(f"{base}/v1/tasks").mock(
        return_value=httpx.Response(200, json={"items": [{"id": "t1"}]})
    )
    respx.get(f"{base}/v1/tasks/t1").mock(
        return_value=httpx.Response(200, json={"id": "t1", "status": "running"})
    )
    respx.post(f"{base}/v1/tasks/t1/cancel").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )
    respx.get(f"{base}/v1/tasks/t1/events").mock(
        return_value=httpx.Response(
            200, text='event: task.completed\ndata: {"ok": true}\n\n'
        )
    )

    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    register_parser(sub)

    out_list = StringIO()
    assert (
        handle_list(
            parser.parse_args(["tasks", "list", "--status", "running"]), out_list
        )
        == 0
    )
    assert json.loads(out_list.getvalue())["items"][0]["id"] == "t1"

    out_get = StringIO()
    assert handle_get(parser.parse_args(["tasks", "get", "t1"]), out_get) == 0
    assert json.loads(out_get.getvalue())["status"] == "running"

    out_cancel = StringIO()
    assert handle_cancel(parser.parse_args(["tasks", "cancel", "t1"]), out_cancel) == 0
    assert json.loads(out_cancel.getvalue())["ok"] is True

    out_watch = StringIO()
    assert handle_watch(parser.parse_args(["tasks", "watch", "t1"]), out_watch) == 0
    assert "event: task.completed" in out_watch.getvalue()
