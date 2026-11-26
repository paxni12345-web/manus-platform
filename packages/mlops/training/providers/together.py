"""Offline Together AI training provider adapter."""

from __future__ import annotations

from packages.mlops.training.providers.base import OfflineProviderAdapter


class TogetherTrainingProvider(OfflineProviderAdapter):
    """Pure-Python offline adapter for Together AI fine-tuning jobs."""

    name: str = "together"
