"""Localized Thai/English server error and email message catalog.

Callers: API error responses, maintenance middleware, and email templates.
Constraints: Every key must exist in both th.yaml and en.yaml.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_DIR = Path(__file__).resolve().parent


class ServerMessageCatalog:
    """Loads and formats localized th/en server messages."""

    def __init__(self, directory: Path = _DIR) -> None:
        self._messages: dict[str, dict[str, str]] = {}
        for locale in ("th", "en"):
            path = directory / f"{locale}.yaml"
            loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            self._messages[locale] = {str(k): str(v) for k, v in loaded.items()}

    def keys(self, locale: str = "en") -> set[str]:
        """Return all message keys defined for locale."""
        return set(self._messages.get(locale, {}))

    def format(self, key: str, *, locale: str = "th", **kwargs: Any) -> str:
        """Render message `key` in `locale` (falling back to 'en')."""
        loc = locale if locale in self._messages else "en"
        template = self._messages[loc].get(key) or self._messages["en"].get(key)
        if template is None:
            raise KeyError(f"Unknown server message key: {key!r}")
        return template.format(**kwargs) if kwargs else template


_DEFAULT_CATALOG = ServerMessageCatalog()


def get_server_message(key: str, *, locale: str = "th", **kwargs: Any) -> str:
    """Format a localized server message from the default catalog."""
    return _DEFAULT_CATALOG.format(key, locale=locale, **kwargs)


__all__ = ["ServerMessageCatalog", "get_server_message"]
