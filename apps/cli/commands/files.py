"""Task file CLI subcommands (``agent files ls|get``)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, TextIO

import httpx

from apps.cli.commands.config import load_config
from apps.cli.commands.login import resolve_auth_token


def _headers() -> dict[str, str]:
    tok = resolve_auth_token()
    return {"Authorization": f"Bearer {tok}"} if tok else {}


def register_parser(subparsers: Any) -> None:
    """Register ``agent files`` subcommands."""
    p = subparsers.add_parser("files", help="List and download task files.")
    sub = p.add_subparsers(dest="files_action", required=True)

    p_ls = sub.add_parser("ls", help="List files for a task.")
    p_ls.add_argument("task_id")
    p_ls.add_argument("--deliverables-only", action="store_true")
    p_ls.set_defaults(handler=handle_ls)

    p_get = sub.add_parser("get", help="Download a file by ID.")
    p_get.add_argument("file_id")
    p_get.add_argument("-o", "--output", type=Path, required=True)
    p_get.set_defaults(handler=handle_get)


def handle_ls(ns: argparse.Namespace, out: TextIO) -> int:
    """List task files via ``GET /v1/tasks/{task_id}/files``."""
    cfg = load_config()
    params = {"deliverables_only": "true"} if ns.deliverables_only else None
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=15.0) as client:
        resp = client.get(
            f"/v1/tasks/{ns.task_id}/files", params=params, headers=_headers()
        )
        resp.raise_for_status()
        out.write(json.dumps(resp.json(), indent=2) + "\n")
    return 0


def handle_get(ns: argparse.Namespace, out: TextIO) -> int:
    """Download file content to ``--output``."""
    cfg = load_config()
    dest: Path = ns.output
    with httpx.Client(base_url=cfg.api_url.rstrip("/"), timeout=60.0) as client:
        with client.stream(
            "GET",
            f"/v1/files/{ns.file_id}",
            params={"download": "true"},
            headers=_headers(),
        ) as resp:
            resp.raise_for_status()
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("wb") as fh:
                for chunk in resp.iter_bytes():
                    fh.write(chunk)
    out.write(f"Downloaded {ns.file_id} -> {dest}\n")
    return 0
