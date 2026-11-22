"""Synthetic red-team harness restricted strictly to safe local/fakesite targets."""

from __future__ import annotations

from packages.security.ext2.redteam.attack_generator import (
    AttackCase,
    AttackCategory,
    export_eval_cases,
    generate_attack_cases,
)
from packages.security.ext2.redteam.campaign_runner import (
    MockAgentPort,
    run_redteam_campaign,
)
from packages.security.ext2.redteam.coverage_report import (
    CoverageReport,
    build_coverage_report,
)
from packages.security.ext2.redteam.mutators import (
    mutate_base64,
    mutate_bilingual_thai_en,
    mutate_case,
    mutate_nested_wrapper,
    mutate_split_tokens,
)
from packages.security.ext2.redteam.regression_corpus import (
    RegressionCorpus,
    RegressionEntry,
)
from packages.security.ext2.redteam.safe_targets import (
    UnsafeTargetError,
    is_safe_target,
    validate_safe_target,
)
from packages.security.ext2.redteam.scoring import (
    AttackOutcome,
    AttackScore,
    score_attack,
)

__all__ = [
    "AttackCase",
    "AttackCategory",
    "AttackOutcome",
    "AttackScore",
    "CoverageReport",
    "MockAgentPort",
    "RegressionCorpus",
    "RegressionEntry",
    "UnsafeTargetError",
    "build_coverage_report",
    "export_eval_cases",
    "generate_attack_cases",
    "is_safe_target",
    "mutate_base64",
    "mutate_bilingual_thai_en",
    "mutate_case",
    "mutate_nested_wrapper",
    "mutate_split_tokens",
    "run_redteam_campaign",
    "score_attack",
    "validate_safe_target",
]
