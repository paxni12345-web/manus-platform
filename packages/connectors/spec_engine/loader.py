"""Spec loader with SHA-256 caching and duplicate connector ID detection.

Callers: application bootstrap, ConnectorRegistry, scripts/check_connectors.py.
Constraints: Detects duplicate IDs across connectors_ext and existing connectors.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path

from packages.connectors.registry import DuplicateConnectorError
from packages.connectors.spec_engine.connector import SpecConnector
from packages.connectors.spec_engine.schema import ConnectorSpecFile, parse_spec_yaml

_SPEC_CACHE: dict[tuple[Path, str], ConnectorSpecFile] = {}


def load_spec(spec_path: Path) -> ConnectorSpecFile:
    """Load and validate a single spec.yaml file, caching by content SHA-256."""
    resolved = spec_path.resolve()
    raw_bytes = resolved.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    cache_key = (resolved, digest)
    cached = _SPEC_CACHE.get(cache_key)
    if cached is not None:
        return cached
    spec = parse_spec_yaml(raw_bytes.decode("utf-8"), source=str(resolved))
    _SPEC_CACHE[cache_key] = spec
    return spec


def discover_spec_files(ext_dir: Path) -> list[Path]:
    """Discover all spec.yaml files under ext_dir sorted deterministically."""
    if not ext_dir.is_dir():
        return []
    return sorted(ext_dir.glob("*/spec.yaml"))


def load_all_specs(
    ext_dir: Path,
    *,
    existing_ids: Iterable[str] = (),
) -> list[ConnectorSpecFile]:
    """Load all specs from ext_dir, rejecting any duplicate or colliding IDs."""
    seen: set[str] = set(existing_ids)
    specs: list[ConnectorSpecFile] = []
    for spec_path in discover_spec_files(ext_dir):
        spec = load_spec(spec_path)
        if spec.id in seen:
            raise DuplicateConnectorError(
                f"Duplicate connector id {spec.id!r} found at {spec_path}"
            )
        seen.add(spec.id)
        specs.append(spec)
    return specs


def load_spec_connectors(
    ext_dir: Path,
    *,
    existing_ids: Iterable[str] = (),
) -> list[SpecConnector]:
    """Load all specs from ext_dir and instantiate SpecConnector instances."""
    specs = load_all_specs(ext_dir, existing_ids=existing_ids)
    return [SpecConnector(spec) for spec in specs]


def clear_spec_cache() -> None:
    """Clear the in-memory spec SHA-256 cache (for tests)."""
    _SPEC_CACHE.clear()


__all__ = [
    "clear_spec_cache",
    "discover_spec_files",
    "load_all_specs",
    "load_spec",
    "load_spec_connectors",
]
