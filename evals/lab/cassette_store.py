"""Cassette store persisting versioned EvalCassettes with secret & PII redaction.

Callers: evals/lab/record_replay.py, CLI, unit tests.
Constraints: Scrubs API keys, tokens, emails, phones, and Thai IDs before saving.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Final

from evals.lab.record_replay import EvalCassette
from packages.config.secrets import REDACTED_MASK
from packages.security.secret_scrubber import scrub_structure

_EMAIL_RE: Final[re.Pattern[str]] = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
_THAI_ID_RE: Final[re.Pattern[str]] = re.compile(r"\b\d{13}\b")
_PHONE_RE: Final[re.Pattern[str]] = re.compile(r"\b(?:\+66|0)[689]\d{8}\b")


def _scrub_pii_text(text: str) -> str:
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    out = _THAI_ID_RE.sub("[REDACTED_ID]", out)
    out = _PHONE_RE.sub("[REDACTED_PHONE]", out)
    return out


def _scrub_pii_structure(value: Any) -> Any:
    if isinstance(value, str):
        return _scrub_pii_text(value)
    if isinstance(value, dict):
        return {k: _scrub_pii_structure(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_pii_structure(item) for item in value]
    return value


def sanitize_cassette(cassette: EvalCassette) -> EvalCassette:
    """Return a copy of `cassette` with all secrets and PII redacted."""
    raw = cassette.model_dump(mode="json")
    scrubbed = scrub_structure(raw)
    cleaned = _scrub_pii_structure(scrubbed)
    return EvalCassette.model_validate(cleaned)


class CassetteStore:
    """Filesystem JSON store for sanitized, prompt/model-versioned cassettes."""

    def __init__(self, root_dir: Path) -> None:
        self._root = root_dir

    def _path_for(self, task_id: str, model: str, prompt_version: str) -> Path:
        safe_model = re.sub(r"[^A-Za-z0-9._-]", "_", model)
        safe_pv = re.sub(r"[^A-Za-z0-9._-]", "_", prompt_version)
        safe_task = re.sub(r"[^A-Za-z0-9._-]", "_", task_id)
        return self._root / safe_task / f"{safe_model}__{safe_pv}.json"

    def save(self, cassette: EvalCassette) -> Path:
        """Scrub secrets and PII, then persist `cassette` to disk."""
        sanitized = sanitize_cassette(cassette)
        path = self._path_for(
            sanitized.task_id, sanitized.model, sanitized.prompt_version
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(sanitized.model_dump_json(indent=2), encoding="utf-8")
        return path

    def load(
        self, task_id: str, model: str, prompt_version: str = "v1"
    ) -> EvalCassette:
        """Load a persisted cassette by `(task_id, model, prompt_version)`."""
        path = self._path_for(task_id, model, prompt_version)
        if not path.is_file():
            raise FileNotFoundError(f"Cassette not found: {path}")
        return EvalCassette.model_validate_json(path.read_text("utf-8"))

    def list_cassettes(self) -> list[Path]:
        """Return sorted list of stored cassette JSON paths."""
        if not self._root.exists():
            return []
        return sorted(self._root.rglob("*.json"))


__all__ = ["REDACTED_MASK", "CassetteStore", "sanitize_cassette"]
