"""Thai register conversion preserving numbers/names and user particle preference."""

from __future__ import annotations

import re
from typing import Final, Literal

from packages.thai.nlp.register import RegisterLevel

PoliteParticle = Literal["none", "ครับ", "ค่ะ", "นะ"]

_CASUAL_TO_FORMAL: Final[tuple[tuple[str, str], ...]] = (
    ("ผมขอ", "ข้าพเจ้าขอ"),
    ("ฉันขอ", "ข้าพเจ้าขอ"),
    ("เราขอ", "ข้าพเจ้าขอ"),
    ("ช่วยหน่อย", "กรุณาให้ความอนุเคราะห์"),
    ("ช่วย", "กรุณา"),
    ("ส่งให้ที", "โปรดจัดส่ง"),
    ("บอกด้วย", "โปรดแจ้งให้ทราบ"),
    ("ได้มั้ย", "ได้หรือไม่"),
    ("ได้ป่าว", "ได้หรือไม่"),
    ("มั้ย", "หรือไม่"),
    ("ป่าว", "หรือไม่"),
    ("เหรอ", "ใช่หรือไม่"),
    ("เดี๋ยว", "อีกสักครู่"),
    ("แป๊บ", "สักครู่"),
    ("ขอบใจ", "ขอขอบคุณ"),
    ("ขอบคุณ", "ขอขอบพระคุณ"),
    ("โอเค", "ตกลง"),
)

_FORMAL_TO_CASUAL: Final[tuple[tuple[str, str], ...]] = (
    ("ข้าพเจ้าขอ", "เราขอ"),
    ("กรุณาให้ความอนุเคราะห์", "ช่วยหน่อย"),
    ("โปรดแจ้งให้ทราบ", "บอกด้วย"),
    ("โปรดจัดส่ง", "ส่งให้ที"),
    ("ขอขอบพระคุณ", "ขอบคุณ"),
    ("ขอแสดงความนับถือ", ""),
    ("จึงเรียนมาเพื่อ", ""),
    ("กรุณา", "ช่วย"),
    ("หรือไม่", "มั้ย"),
    ("ตกลง", "โอเค"),
)

_TRAILING_PARTICLE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:\s*(?:ครับ|ค่ะ|คะ|นะ|จ้า|จ๊ะ|ง่ะ|อ่ะ|อะ))+\s*$"
)


def convert_register(
    text: str,
    *,
    target: RegisterLevel | str = RegisterLevel.formal,
    particle: PoliteParticle = "none",
) -> str:
    """Convert Thai text register while preserving numbers/names and particle choice."""
    if not text:
        return ""
    target_level = RegisterLevel(target)
    if particle not in {"none", "ครับ", "ค่ะ", "นะ"}:
        raise ValueError(f"Unsupported particle: {particle!r}")

    out = text.strip()
    out = _TRAILING_PARTICLE_RE.sub("", out).strip()

    replacements = (
        _CASUAL_TO_FORMAL
        if target_level in {RegisterLevel.formal, RegisterLevel.semi_formal}
        else _FORMAL_TO_CASUAL
    )
    for src, dst in replacements:
        if src in out:
            out = out.replace(src, dst)

    out = re.sub(r"\s{2,}", " ", out).strip()
    if particle != "none" and out:
        out = f"{out}{particle}"
    return out


__all__ = ["PoliteParticle", "convert_register"]
