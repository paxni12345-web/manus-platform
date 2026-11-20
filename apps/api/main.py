"""ASGI and uvicorn entrypoint for the FastAPI backend application.

Exposes both ``create_app`` (for ``scripts/gen_openapi.py`` and ASGI workers)
and module-level ``app`` for ``uvicorn apps.api.main:app``.
"""

from __future__ import annotations

import importlib

from apps.api.app_factory import create_app
from packages.config.settings import get_settings

app = create_app()


def main() -> None:
    """Launch the uvicorn HTTP server with settings-configured host and port."""
    settings = get_settings()
    uvicorn = importlib.import_module("uvicorn")
    uvicorn.run(
        "apps.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        log_level=settings.observability.log_level.lower(),
    )


if __name__ == "__main__":
    main()


__all__ = ["app", "create_app", "main"]
