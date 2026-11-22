"""Unit tests for evals/lab/cassette_store.py secret and PII redaction."""

from __future__ import annotations

from pathlib import Path

from evals.lab.cassette_store import CassetteStore
from evals.lab.record_replay import CassetteRecorder


def test_cassette_store_redacts_keys_and_pii_before_saving(tmp_path: Path) -> None:
    rec = CassetteRecorder(
        cassette_id="cas-sec",
        task_id="T99",
        model="claude-test",
        prompt_version="v3",
    )
    rec.record(
        "llm",
        "chat",
        {
            "api_key": "sk-ant-supersecretkey1234567890",
            "authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.abcdef.ghijkl",
            "user_email": "somchai@example.com",
            "thai_id": "1234567890123",
            "phone": "0812345678",
        },
        {"reply": "Contact alice@company.co.th or use sk-proj-abcdef1234567890abcdef"},
    )

    store = CassetteStore(tmp_path / "cassettes")
    saved_path = store.save(rec.build())
    raw_text = saved_path.read_text("utf-8")

    assert "sk-ant-" not in raw_text
    assert "sk-proj-" not in raw_text
    assert "eyJhbGciOiJIUzI1NiJ9" not in raw_text
    assert "somchai@example.com" not in raw_text
    assert "alice@company.co.th" not in raw_text
    assert "1234567890123" not in raw_text
    assert "0812345678" not in raw_text

    loaded = store.load("T99", "claude-test", "v3")
    assert loaded.task_id == "T99"
    assert loaded.prompt_version == "v3"
    assert len(store.list_cassettes()) == 1
