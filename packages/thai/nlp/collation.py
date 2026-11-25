"""Thai dictionary collation (พจนานุกรม) sort key without ICU dependency."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

_CONSONANT_ORDER: Final[str] = "กขฃคฅฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรฤลฦวศษสหฬอฮ"
_LEADING_VOWELS: Final[frozenset[str]] = frozenset("เแโใไ")
_VOWEL_ORDER: Final[str] = "ะ\u0e31าำ\u0e34\u0e35\u0e36\u0e37\u0e38\u0e39เแโใไ"
_TONE_ORDER: Final[str] = "\u0e47\u0e48\u0e49\u0e4a\u0e4b\u0e4c\u0e4d"

_PRIMARY_RANK: Final[dict[str, int]] = {
    **{ch: idx + 1 for idx, ch in enumerate(_CONSONANT_ORDER)},
    **{ch: 100 + idx for idx, ch in enumerate(_VOWEL_ORDER)},
}
_TONE_RANK: Final[dict[str, int]] = {ch: idx + 1 for idx, ch in enumerate(_TONE_ORDER)}


def thai_sort_key(text: str) -> tuple[tuple[int, ...], tuple[int, ...], str]:
    """Compute Royal Institute Thai dictionary sort key.

    Leading vowels (เ แ โ ใ ไ) are weighted after their following consonant.
    """
    primary: list[int] = []
    secondary: list[int] = []
    chars = list(text)
    idx = 0
    n = len(chars)
    while idx < n:
        ch = chars[idx]
        if ch in _LEADING_VOWELS and idx + 1 < n and chars[idx + 1] in _CONSONANT_ORDER:
            primary.append(_PRIMARY_RANK[chars[idx + 1]])
            primary.append(_PRIMARY_RANK[ch])
            idx += 2
            continue
        if ch in _PRIMARY_RANK:
            primary.append(_PRIMARY_RANK[ch])
        elif ch in _TONE_RANK:
            secondary.append(_TONE_RANK[ch])
        else:
            primary.append(1000 + ord(ch))
        idx += 1
    return (tuple(primary), tuple(secondary), text)


def thai_sorted(items: Iterable[str], *, reverse: bool = False) -> list[str]:
    """Sort an iterable of Thai strings according to Thai dictionary order."""
    return sorted(items, key=thai_sort_key, reverse=reverse)


__all__ = ["thai_sort_key", "thai_sorted"]
