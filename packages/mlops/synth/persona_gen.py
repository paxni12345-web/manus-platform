"""Synthetic user persona generator supporting multiple Thai language registers."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum


class ThaiRegister(StrEnum):
    official = "official"
    polite = "polite"
    casual = "casual"


@dataclass(frozen=True, slots=True)
class SyntheticPersona:
    persona_id: str
    display_alias: str
    register: ThaiRegister
    sample_utterance: str
    is_synthetic: bool = True


_ALIASES: tuple[str, ...] = (
    "สมชาย_จำลอง",
    "สมหญิง_ทดสอบ",
    "นภา_สังเคราะห์",
    "กิตติ_ตัวอย่าง",
)

_TEMPLATES: dict[ThaiRegister, tuple[str, ...]] = {
    ThaiRegister.official: (
        "ขอความอนุเคราะห์ตรวจสอบเอกสารราชการฉบับร่างด้วยครับ",
        "โปรดจัดทำบันทึกข้อความสรุปผลการดำเนินงานตามระเบียบ",
    ),
    ThaiRegister.polite: (
        "รบกวนช่วยสรุปรายงานการประชุมให้หน่อยนะครับ",
        "ช่วยตรวจสอบตารางนัดหมายสัปดาห์หน้าให้หน่อยค่ะ",
    ),
    ThaiRegister.casual: (
        "ช่วยเช็กโค้ดตรงนี้ให้ทีนะ",
        "สรุปไฟล์นี้แบบสั้นๆ ให้หน่อย",
    ),
}


class PersonaGenerator:
    """Generates purely synthetic personas across Thai formality registers."""

    def __init__(self, seed: int = 42) -> None:
        self._rng = random.Random(seed)  # noqa: S311

    def generate(
        self, count: int, register: ThaiRegister | None = None
    ) -> list[SyntheticPersona]:
        if count < 0:
            raise ValueError("count must be non-negative")
        registers = (register,) if register is not None else tuple(ThaiRegister)
        personas: list[SyntheticPersona] = []
        for idx in range(count):
            reg = registers[idx % len(registers)]
            alias = _ALIASES[self._rng.randrange(len(_ALIASES))]
            utterance = self._rng.choice(_TEMPLATES[reg])
            personas.append(
                SyntheticPersona(
                    persona_id=f"persona-syn-{idx}",
                    display_alias=f"{alias}_{idx}",
                    register=reg,
                    sample_utterance=utterance,
                    is_synthetic=True,
                )
            )
        return personas
