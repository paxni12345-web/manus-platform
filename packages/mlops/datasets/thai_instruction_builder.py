"""Thai instruction dataset builder balancing formality registers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ThaiRegister(StrEnum):
    """Thai language formality/register levels."""

    formal = "formal"
    semi_formal = "semi_formal"
    casual = "casual"
    technical = "technical"


@dataclass(frozen=True, slots=True)
class ThaiInstructionExample:
    """Thai instruction-response pair tagged with language register."""

    example_id: str
    instruction: str
    response: str
    register: ThaiRegister


class ThaiInstructionBuilder:
    """Samples Thai instruction examples to match a target register distribution."""

    def classify_register(self, text: str) -> ThaiRegister:
        """Heuristically classify Thai register when no explicit label is given."""
        if any(tok in text for tok in ("เรียน", "กรุณา", "ขอความอนุเคราะห์", "ฯพณฯ")):
            return ThaiRegister.formal
        if any(tok in text for tok in ("API", "SQL", "JSON", "ฟังก์ชัน", "พารามิเตอร์")):
            return ThaiRegister.technical
        if any(tok in text for tok in ("จ้า", "นะ", "อะ", "ป่ะ", "ไง")):
            return ThaiRegister.casual
        return ThaiRegister.semi_formal

    def build_balanced(
        self,
        candidates: tuple[ThaiInstructionExample, ...],
        *,
        target_distribution: dict[ThaiRegister, float],
        total_count: int,
    ) -> tuple[ThaiInstructionExample, ...]:
        """Select up to total_count examples matching target_distribution ratios."""
        if total_count <= 0:
            return ()
        by_register: dict[ThaiRegister, list[ThaiInstructionExample]] = {
            reg: [] for reg in ThaiRegister
        }
        for ex in candidates:
            by_register[ex.register].append(ex)

        selected: list[ThaiInstructionExample] = []
        for reg, ratio in target_distribution.items():
            quota = int(round(total_count * ratio))
            pool = by_register.get(reg, [])
            selected.extend(pool[:quota])

        return tuple(selected[:total_count])
