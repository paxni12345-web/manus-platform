"""CLI configuration management (``agent config get|set|list``)."""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, TextIO

DEFAULT_API_URL = "https://api.iris.example.com"


@dataclass
class CliConfig:
    """Persisted CLI config stored under ``~/.config/manus-agent/config.json``."""

    api_url: str = DEFAULT_API_URL
    org: str = ""


def config_dir() -> Path:
    """Return the user CLI configuration directory."""
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "manus-agent"


def config_path() -> Path:
    """Return the path to ``config.json``."""
    return config_dir() / "config.json"


def load_config(path: Path | None = None) -> CliConfig:
    """Load CLI configuration from disk, returning defaults if absent."""
    target = path or config_path()
    if not target.exists():
        return CliConfig(api_url=os.environ.get("IRIS_API_BASE", DEFAULT_API_URL))
    raw = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return CliConfig()
    return CliConfig(
        api_url=str(raw.get("api_url") or DEFAULT_API_URL),
        org=str(raw.get("org") or ""),
    )


def save_config(cfg: CliConfig, path: Path | None = None) -> Path:
    """Persist ``cfg`` to disk with restrictive ``0o600`` permissions."""
    target = path or config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(asdict(cfg), indent=2) + "\n"
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, payload.encode("utf-8"))
    finally:
        os.close(fd)
    return target


def register_parser(subparsers: Any) -> None:
    """Register ``agent config`` subcommands."""
    p = subparsers.add_parser("config", help="Read or write CLI settings.")
    sub = p.add_subparsers(dest="config_action", required=True)

    p_get = sub.add_parser("get", help="Get a configuration value.")
    p_get.add_argument("key", choices=("api_url", "org"))
    p_get.set_defaults(handler=handle_get)

    p_set = sub.add_parser("set", help="Set a configuration value.")
    p_set.add_argument("key", choices=("api_url", "org"))
    p_set.add_argument("value")
    p_set.set_defaults(handler=handle_set)

    p_list = sub.add_parser("list", help="Show all configuration values.")
    p_list.set_defaults(handler=handle_list)


def handle_get(ns: argparse.Namespace, out: TextIO) -> int:
    """Print the requested configuration key."""
    cfg = load_config()
    out.write(f"{getattr(cfg, ns.key)}\n")
    return 0


def handle_set(ns: argparse.Namespace, out: TextIO) -> int:
    """Update a configuration key and save to disk."""
    cfg = load_config()
    setattr(cfg, ns.key, str(ns.value))
    saved = save_config(cfg)
    out.write(f"Updated {ns.key} in {saved}\n")
    return 0


def handle_list(ns: argparse.Namespace, out: TextIO) -> int:
    """Print the full configuration as JSON."""
    _ = ns
    cfg = load_config()
    out.write(json.dumps(asdict(cfg), indent=2) + "\n")
    return 0
