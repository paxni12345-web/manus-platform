"""Unit tests for LocalModelManager."""

from __future__ import annotations

from packages.llm.local.health import LocalBackend
from packages.llm.local.model_manager import (
    LocalModelManager,
    LocalModelSpec,
    ResourceSnapshot,
)


def test_insufficient_resources_refuses_load() -> None:
    mgr = LocalModelManager(
        resource_probe=lambda: ResourceSnapshot(
            free_ram_mb=2048, free_vram_mb=1024, free_disk_mb=50_000
        )
    )
    spec = LocalModelSpec(
        model_id="llama3.3:70b",
        backend=LocalBackend.ollama,
        required_ram_mb=16_384,
        required_vram_mb=8_192,
    )
    res = mgr.load(spec)
    assert res.loaded is False
    assert "insufficient_ram" in res.reason
    assert mgr.list_loaded() == ()


def test_sufficient_resources_loads_and_unloads() -> None:
    mgr = LocalModelManager(
        resource_probe=lambda: ResourceSnapshot(
            free_ram_mb=32_768, free_vram_mb=24_576, free_disk_mb=100_000
        )
    )
    spec = LocalModelSpec(
        model_id="qwen2.5:14b",
        backend=LocalBackend.vllm,
        required_ram_mb=8_192,
        required_vram_mb=8_192,
    )
    assert mgr.load(spec).loaded is True
    assert mgr.list_loaded() == ("qwen2.5:14b",)
    assert mgr.unload("qwen2.5:14b") is True
    assert mgr.list_loaded() == ()
