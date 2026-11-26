"""Offline Modal on-demand GPU training provider adapter."""

from __future__ import annotations

from packages.mlops.training.providers.base import OfflineProviderAdapter


class ModalTrainingProvider(OfflineProviderAdapter):
    """Pure-Python offline adapter for Modal GPU training jobs."""

    name: str = "modal"
