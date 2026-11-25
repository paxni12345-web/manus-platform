"""Read-only CLI version check command (``agent update``)."""

from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version
from typing import Any, TextIO

import httpx

from apps.cli.commands.config import load_config

PACKAGE_NAME = "manus-platform"


def current_version() -> str:
    """Return the installed package version, or ``0.1.0`` when running from source."""
    try:
        return version(PACKAGE_NAME)
    except PackageNotFoundError:
        return "0.1.0"


def _parse_semver(raw: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in raw.lstrip("v").split(".")[:3]:
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def check_latest_version(
    *,
    base_url: str | None = None,
    client: httpx.Client | None = None,
) -> tuple[str, str | None, bool]:
    """Check ``/healthz`` for server/CLI version without mutating any local state."""
    installed = current_version()
    url = (base_url or load_config().api_url).rstrip("/")
    owns = client is None
    http = client or httpx.Client(base_url=url, timeout=5.0)
    try:
        resp = http.get("/healthz")
        resp.raise_for_status()
        latest_raw = resp.json().get("version")
        latest = str(latest_raw) if latest_raw else None
    except Exception:
        latest = None
    finally:
        if owns:
            http.close()

    has_update = bool(latest and _parse_semver(latest) > _parse_semver(installed))
    return installed, latest, has_update


def register_parser(subparsers: Any) -> None:
    """Register ``agent update`` subcommand."""
    p = subparsers.add_parser(
        "update", help="Check for newer CLI versions (read-only)."
    )
    p.add_argument("--api-url", default=None)
    p.set_defaults(handler=handle_update)


def handle_update(ns: argparse.Namespace, out: TextIO) -> int:
    """Report current and latest available versions without auto-updating."""
    installed, latest, has_update = check_latest_version(base_url=ns.api_url)
    if latest is None:
        out.write(f"Current version: {installed} (unable to reach version endpoint)\n")
        return 0
    if has_update:
        out.write(
            f"Update available: {installed} -> {latest}. "
            "Run `pip install --upgrade manus-platform` to upgrade.\n"
        )
    else:
        out.write(f"CLI is up to date ({installed}).\n")
    return 0
