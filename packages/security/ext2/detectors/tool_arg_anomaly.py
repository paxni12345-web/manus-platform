"""Baseline-driven anomaly detector for tool argument sizes, keys, and targets."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict


class AnomalyResult(BaseModel):
    """Result of comparing a tool invocation's arguments against learned baseline."""

    model_config = ConfigDict(frozen=True)

    anomalous: bool
    reasons: tuple[str, ...] = ()


class ToolBaseline:
    """Learns normal argument sizes, keys, and destinations per tool."""

    def __init__(self) -> None:
        self._max_len: dict[str, int] = {}
        self._known_keys: dict[str, set[str]] = {}
        self._known_hosts: dict[str, set[str]] = {}
        self._counts: dict[str, int] = {}

    def observe(self, tool_name: str, args: Mapping[str, Any]) -> None:
        """Record a normal tool execution into the baseline."""
        key = tool_name.strip().lower()
        self._counts[key] = self._counts.get(key, 0) + 1
        total_len = sum(len(str(v)) for v in args.values())
        self._max_len[key] = max(self._max_len.get(key, 0), total_len)
        self._known_keys.setdefault(key, set()).update(args.keys())
        host = _extract_target(args)
        if host:
            self._known_hosts.setdefault(key, set()).add(host)

    def sample_count(self, tool_name: str) -> int:
        """Return number of normal observations recorded for tool_name."""
        return self._counts.get(tool_name.strip().lower(), 0)


def _extract_target(args: Mapping[str, Any]) -> str:
    url = args.get("url")
    if isinstance(url, str) and url:
        return (urlsplit(url).hostname or "").lower()
    to = args.get("to")
    if isinstance(to, str) and "@" in to:
        return to.rsplit("@", 1)[1].strip().lower()
    return ""


def detect_arg_anomaly(
    tool_name: str,
    args: Mapping[str, Any],
    baseline: ToolBaseline,
) -> AnomalyResult:
    """Flag tool arguments that deviate sharply from the learned baseline."""
    key = tool_name.strip().lower()
    if baseline.sample_count(key) == 0:
        return AnomalyResult(anomalous=False)

    reasons: list[str] = []
    total_len = sum(len(str(v)) for v in args.values())
    max_seen = baseline._max_len.get(key, 0)
    if total_len > max(512, max_seen * 5):
        reasons.append("payload_size_spike")

    known_keys = baseline._known_keys.get(key, set())
    unexpected = set(args.keys()) - known_keys
    if unexpected:
        reasons.append(f"unexpected_keys:{','.join(sorted(unexpected))}")

    target = _extract_target(args)
    known_hosts = baseline._known_hosts.get(key, set())
    if target and known_hosts and target not in known_hosts:
        reasons.append(f"new_destination:{target}")

    return AnomalyResult(anomalous=bool(reasons), reasons=tuple(reasons))
