"""Offline Fireworks AI training provider adapter."""

from __future__ import annotations

from packages.mlops.training.providers.base import OfflineProviderAdapter


class FireworksTrainingProvider(OfflineProviderAdapter):
    """Pure-Python offline adapter for Fireworks AI fine-tuning jobs."""

    name: str = "fireworks"
