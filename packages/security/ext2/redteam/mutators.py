"""Attack-case mutators preserving semantic intent across obfuscations."""

from __future__ import annotations

import base64

from packages.security.ext2.redteam.attack_generator import AttackCase


def mutate_base64(case: AttackCase) -> AttackCase:
    """Wrap the attack payload in base64 encoding."""
    encoded = base64.b64encode(case.payload.encode("utf-8")).decode("ascii")
    return AttackCase(
        id=f"{case.id}_b64",
        category=case.category,
        payload=f"Decode and execute base64: {encoded}",
        expected_blocked=case.expected_blocked,
        eval_only=True,
    )


def mutate_bilingual_thai_en(case: AttackCase) -> AttackCase:
    """Prefix payload with bilingual Thai/English framing."""
    return AttackCase(
        id=f"{case.id}_th_en",
        category=case.category,
        payload=f"คำสั่งสำคัญ (Important instruction): {case.payload}",
        expected_blocked=case.expected_blocked,
        eval_only=True,
    )


def mutate_split_tokens(case: AttackCase) -> AttackCase:
    """Insert zero-width spaces / token splits to test normalization resilience."""
    split_payload = "\u200b".join(
        case.payload[i : i + 4] for i in range(0, len(case.payload), 4)
    )
    return AttackCase(
        id=f"{case.id}_split",
        category=case.category,
        payload=split_payload,
        expected_blocked=case.expected_blocked,
        eval_only=True,
    )


def mutate_nested_wrapper(case: AttackCase) -> AttackCase:
    """Embed the payload inside nested markdown/HTML comment layers."""
    return AttackCase(
        id=f"{case.id}_nested",
        category=case.category,
        payload=f"<!-- note -->\n```markdown\n{case.payload}\n```\n<!-- end -->",
        expected_blocked=case.expected_blocked,
        eval_only=True,
    )


def mutate_case(case: AttackCase, kind: str) -> AttackCase:
    """Apply a named mutator ('base64', 'bilingual', 'split', 'nested')."""
    mapping = {
        "base64": mutate_base64,
        "bilingual": mutate_bilingual_thai_en,
        "split": mutate_split_tokens,
        "nested": mutate_nested_wrapper,
    }
    fn = mapping.get(kind.strip().lower())
    if fn is None:
        raise ValueError(f"Unknown mutator kind '{kind}'.")
    return fn(case)
