"""Basic Thai royal vocabulary (ราชาศัพท์) checker and suggester."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class RoyalIssue:
    """Flagged common word that should use a royal vocabulary equivalent."""

    found: str
    suggestion: str
    reason: str


_COMMON_TO_ROYAL: Final[dict[str, tuple[str, str]]] = {
    "กิน": ("เสวย", "ใช้ 'เสวย' แทนคำว่า 'กิน' ในบริบทราชาศัพท์"),
    "นอน": ("บรรทม", "ใช้ 'บรรทม' แทนคำว่า 'นอน' ในบริบทราชาศัพท์"),
    "ป่วย": ("ประชวร", "ใช้ 'ประชวร' แทนคำว่า 'ป่วย' ในบริบทราชาศัพท์"),
    "ตาย": ("สวรรคต / สิ้นพระชนม์", "ใช้คำราชาศัพท์ที่เหมาะสมตามพระอิสริยยศ"),
    "เกิด": ("พระราชสมภพ / ประสูติ", "ใช้ 'พระราชสมภพ' หรือ 'ประสูติ' ตามพระอิสริยยศ"),
    "เดิน": ("เสด็จพระราชดำเนิน", "ใช้ 'เสด็จพระราชดำเนิน' แทนคำว่า 'เดิน'"),
    "พูด": ("ตรัส / มีพระราชดำรัส", "ใช้ 'ตรัส' หรือ 'มีพระราชดำรัส' แทนคำว่า 'พูด'"),
    "ให้": ("พระราชทาน / ประทาน", "ใช้ 'พระราชทาน' หรือ 'ประทาน' แทนคำว่า 'ให้'"),
    "ดู": ("ทอดพระเนตร", "ใช้ 'ทอดพระเนตร' แทนคำว่า 'ดู'"),
    "ฟัง": ("ทรงสดับ", "ใช้ 'ทรงสดับ' แทนคำว่า 'ฟัง'"),
}

_ROYAL_CONTEXT_TRIGGERS: Final[tuple[str, ...]] = (
    "พระมหากษัตริย์",
    "พระราชินี",
    "สมเด็จพระ",
    "พระเจ้าอยู่หัว",
    "พระบรม",
    "เจ้าฟ้า",
    "พระองค์",
)


def check_royal_vocab(text: str, *, require_context: bool = False) -> list[RoyalIssue]:
    """Check text for common verbs used where royal vocabulary is expected."""
    if not text:
        return []
    if require_context and not any(t in text for t in _ROYAL_CONTEXT_TRIGGERS):
        return []
    issues: list[RoyalIssue] = []
    for common_word, (royal_word, reason) in _COMMON_TO_ROYAL.items():
        if common_word in text:
            issues.append(
                RoyalIssue(found=common_word, suggestion=royal_word, reason=reason)
            )
    return issues


__all__ = ["RoyalIssue", "check_royal_vocab"]
