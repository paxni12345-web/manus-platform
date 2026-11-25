"""Unit tests for apps/cli/commands/schedules.py CLI subcommands."""

from __future__ import annotations

import argparse
import json
from io import StringIO

import httpx
import pytest
import respx

from apps.cli.commands.config import CliConfig
from apps.cli.commands.schedules import (
    handle_create,
    handle_list,
    handle_pause,
    handle_run,
    register_parser,
)


@respx.mock
def test_schedules_cli_create_list_pause_run_and_invalid_cron_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = "https://api.cli.test"
    monkeypatch.setattr(
        "apps.cli.commands.schedules.load_config", lambda: CliConfig(api_url=base)
    )
    monkeypatch.setattr(
        "apps.cli.commands.schedules.resolve_auth_token", lambda: "tok-test"
    )

    def post_schedule(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if body["cron_expr"] == "bad-cron":
            return httpx.Response(422, json={"detail": "Invalid cron expression"})
        return httpx.Response(200, json={"id": "s1", "name": body["name"]})

    respx.post(f"{base}/v1/schedules").mock(side_effect=post_schedule)
    respx.get(f"{base}/v1/schedules").mock(
        return_value=httpx.Response(200, json={"schedules": [{"id": "s1"}]})
    )
    respx.post(f"{base}/v1/schedules/s1/pause").mock(
        return_value=httpx.Response(200, json={"enabled": False})
    )
    respx.post(f"{base}/v1/schedules/s1/run").mock(
        return_value=httpx.Response(200, json={"task_id": "t-99"})
    )

    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    register_parser(sub)

    out_create = StringIO()
    ns_ok = parser.parse_args(
        [
            "schedules",
            "create",
            "--name",
            "daily",
            "--cron",
            "0 9 * * *",
            "--prompt",
            "report",
        ]
    )
    assert handle_create(ns_ok, out_create) == 0
    assert json.loads(out_create.getvalue())["id"] == "s1"

    ns_bad = parser.parse_args(
        [
            "schedules",
            "create",
            "--name",
            "bad",
            "--cron",
            "bad-cron",
            "--prompt",
            "report",
        ]
    )
    with pytest.raises(httpx.HTTPStatusError):
        handle_create(ns_bad, StringIO())

    out_list = StringIO()
    assert handle_list(parser.parse_args(["schedules", "list"]), out_list) == 0
    assert json.loads(out_list.getvalue())["schedules"][0]["id"] == "s1"

    out_pause = StringIO()
    assert handle_pause(parser.parse_args(["schedules", "pause", "s1"]), out_pause) == 0
    assert json.loads(out_pause.getvalue())["enabled"] is False

    out_run = StringIO()
    assert handle_run(parser.parse_args(["schedules", "run", "s1"]), out_run) == 0
    assert json.loads(out_run.getvalue())["task_id"] == "t-99"
