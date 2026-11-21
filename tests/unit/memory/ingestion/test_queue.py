"""Unit tests for bounded per-owner IngestionQueue."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.memory.ingestion.queue import IngestionJob, IngestionQueue


def test_ingestion_queue_enforces_per_owner_bound() -> None:
    queue = IngestionQueue(max_per_owner=2)
    j1 = IngestionJob(document_id="d1", owner_id="u1", title="Doc 1", storage_key="k1")
    j2 = IngestionJob(document_id="d2", owner_id="u1", title="Doc 2", storage_key="k2")
    j3 = IngestionJob(document_id="d3", owner_id="u1", title="Doc 3", storage_key="k3")
    queue.enqueue(j1)
    queue.enqueue(j2)
    assert queue.depth("u1") == 2

    with pytest.raises(AppError) as exc_info:
        queue.enqueue(j3)
    assert exc_info.value.code == ErrorCode.MEMORY_LIMIT_EXCEEDED

    assert queue.dequeue() == j1
    assert queue.dequeue() == j2
    assert queue.dequeue() is None
