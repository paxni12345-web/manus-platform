"""Offline Google Vertex AI training provider adapter."""

from __future__ import annotations

from packages.mlops.training.providers.base import OfflineProviderAdapter


class VertexTrainingProvider(OfflineProviderAdapter):
    """Pure-Python offline adapter for Vertex AI custom/tuning jobs."""

    name: str = "vertex"
