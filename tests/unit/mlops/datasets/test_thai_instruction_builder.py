"""Unit tests for ThaiInstructionBuilder register distribution."""

from __future__ import annotations

from collections import Counter

from packages.mlops.datasets.thai_instruction_builder import (
    ThaiInstructionBuilder,
    ThaiInstructionExample,
    ThaiRegister,
)


def test_target_register_distribution_met() -> None:
    builder = ThaiInstructionBuilder()
    candidates = tuple(
        [
            ThaiInstructionExample(f"f-{i}", "เรียน...", "ครับ", ThaiRegister.formal)
            for i in range(5)
        ]
        + [
            ThaiInstructionExample(f"c-{i}", "ทำไงอะ", "แบบนี้จ้า", ThaiRegister.casual)
            for i in range(5)
        ]
        + [
            ThaiInstructionExample(
                f"t-{i}", "เขียน SQL", "SELECT 1", ThaiRegister.technical
            )
            for i in range(5)
        ]
    )
    selected = builder.build_balanced(
        candidates,
        target_distribution={
            ThaiRegister.formal: 0.4,
            ThaiRegister.casual: 0.4,
            ThaiRegister.technical: 0.2,
        },
        total_count=10,
    )
    counts = Counter(ex.register for ex in selected)
    assert len(selected) == 10
    assert counts[ThaiRegister.formal] == 4
    assert counts[ThaiRegister.casual] == 4
    assert counts[ThaiRegister.technical] == 2
