"""Unit tests for `env_pdf_extraction` RL environment and verifier."""

from __future__ import annotations

from packages.mlops.envs.families.env_pdf_extraction.env import EnvPdfExtractionEnv


def test_env_pdf_extraction_reset_step_verify() -> None:
    env = EnvPdfExtractionEnv()
    obs = env.reset()
    assert obs["completed"] is False
    obs2, reward, done = env.step({"kind": "complete"})
    assert obs2["completed"] is True
    assert reward == 1.0
    assert done is True
