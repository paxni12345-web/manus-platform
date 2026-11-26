"""Analytics table schema registry enforcing version bumps on schema changes."""

from __future__ import annotations

from dataclasses import dataclass, field


class SchemaVersionConflictError(ValueError):
    """Raised when a schema changes without incrementing its version."""


@dataclass(frozen=True, slots=True)
class AnalyticsTableSchema:
    """Versioned column definition for an analytics warehouse table."""

    table_name: str
    version: int
    columns: dict[str, str]


@dataclass(slots=True)
class SchemaRegistry:
    """In-memory registry of versioned analytics table schemas."""

    _versions: dict[str, dict[int, AnalyticsTableSchema]] = field(default_factory=dict)

    def register(self, schema: AnalyticsTableSchema) -> AnalyticsTableSchema:
        """Register a schema, requiring a higher version if columns changed."""
        if schema.version < 1:
            raise ValueError("Schema version must be >= 1")
        table_versions = self._versions.setdefault(schema.table_name, {})
        existing = table_versions.get(schema.version)
        if existing is not None:
            if existing.columns != schema.columns:
                raise SchemaVersionConflictError(
                    f"Schema {schema.table_name!r} changed; "
                    f"must bump version past {schema.version}"
                )
            return existing

        if table_versions:
            latest_ver = max(table_versions.keys())
            latest = table_versions[latest_ver]
            if schema.version <= latest_ver and latest.columns != schema.columns:
                raise SchemaVersionConflictError(
                    f"New schema for {schema.table_name!r} "
                    f"must exceed version {latest_ver}"
                )
        table_versions[schema.version] = schema
        return schema

    def get_latest(self, table_name: str) -> AnalyticsTableSchema:
        """Return the highest-versioned schema for table_name."""
        table_versions = self._versions.get(table_name)
        if not table_versions:
            raise KeyError(f"Unknown analytics table: {table_name}")
        return table_versions[max(table_versions.keys())]
