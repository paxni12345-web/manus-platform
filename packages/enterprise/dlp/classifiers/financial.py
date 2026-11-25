"""Confidential financial information classifier (M&A, earnings, forecasts)."""

from __future__ import annotations

import re

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match

_DEFAULT_FINANCIAL_TERMS: tuple[str, ...] = (
    "M&A",
    "merger",
    "acquisition",
    "EBITDA",
    "unannounced earnings",
    "insider financial",
    "งบการเงินลับ",
    "ควบรวมกิจการ",
    "ประมาณการรายได้ลับ",
)
_AMOUNT_RE = re.compile(
    r"(?:USD|THB|฿|\$)\s?\d[\d,]*(?:\.\d+)?\s?(?:M|B|million|billion|ล้าน|พันล้าน)?",
    re.IGNORECASE,
)


class FinancialClassifier:
    """Detects confidential financial keywords and sensitive monetary figures."""

    def __init__(
        self,
        org_terms: tuple[str, ...] = _DEFAULT_FINANCIAL_TERMS,
    ) -> None:
        self._terms = org_terms

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Scan text for confidential financial terms and nearby monetary amounts."""
        matches: list[ClassifierMatch] = []
        has_fin_context = False
        for term in self._terms:
            for m in re.finditer(re.escape(term), text, re.IGNORECASE):
                has_fin_context = True
                matches.append(
                    make_match(
                        "financial_confidential",
                        text,
                        m.start(),
                        m.end(),
                        severity="high",
                    )
                )
        if has_fin_context:
            for m in _AMOUNT_RE.finditer(text):
                matches.append(
                    make_match(
                        "financial_amount",
                        text,
                        m.start(),
                        m.end(),
                        severity="high",
                    )
                )
        return matches


__all__ = ["FinancialClassifier"]
