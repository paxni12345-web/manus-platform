"""N-gram and hash contamination checker across eval and train sets."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ContaminationMatch:
    eval_id: str
    train_id: str
    match_type: str
    overlap_ratio: float


@dataclass(frozen=True, slots=True)
class ContaminationReport:
    total_eval_items: int
    contaminated_count: int
    contamination_rate: float
    matches: tuple[ContaminationMatch, ...]
    passed: bool


class ContaminationChecker:
    """Detects exact and n-gram overlap between benchmark items and training samples."""

    def __init__(self, ngram_size: int = 5, overlap_threshold: float = 0.5) -> None:
        if ngram_size < 1:
            raise ValueError("ngram_size must be >= 1")
        self.ngram_size = ngram_size
        self.overlap_threshold = overlap_threshold

    def check(
        self,
        eval_items: dict[str, str],
        train_items: dict[str, str],
        *,
        max_allowed_rate: float = 0.0,
    ) -> ContaminationReport:
        train_hashes = {self._hash_norm(txt): tid for tid, txt in train_items.items()}
        train_ngrams = {tid: self._ngrams(txt) for tid, txt in train_items.items()}

        matches: list[ContaminationMatch] = []
        contaminated_evals: set[str] = set()

        for eid, etxt in eval_items.items():
            ehash = self._hash_norm(etxt)
            if ehash in train_hashes:
                contaminated_evals.add(eid)
                matches.append(
                    ContaminationMatch(
                        eval_id=eid,
                        train_id=train_hashes[ehash],
                        match_type="exact",
                        overlap_ratio=1.0,
                    )
                )
                continue

            e_ng = self._ngrams(etxt)
            if not e_ng:
                continue
            for tid, t_ng in train_ngrams.items():
                if not t_ng:
                    continue
                ratio = len(e_ng & t_ng) / len(e_ng)
                if ratio >= self.overlap_threshold:
                    contaminated_evals.add(eid)
                    matches.append(
                        ContaminationMatch(
                            eval_id=eid,
                            train_id=tid,
                            match_type="ngram",
                            overlap_ratio=ratio,
                        )
                    )
                    break

        total = len(eval_items)
        rate = len(contaminated_evals) / total if total else 0.0
        return ContaminationReport(
            total_eval_items=total,
            contaminated_count=len(contaminated_evals),
            contamination_rate=rate,
            matches=tuple(matches),
            passed=rate <= max_allowed_rate,
        )

    @staticmethod
    def _norm_tokens(text: str) -> list[str]:
        return re.findall(r"\w+", text.lower())

    def _hash_norm(self, text: str) -> str:
        joined = " ".join(self._norm_tokens(text))
        return hashlib.sha256(joined.encode()).hexdigest()

    def _ngrams(self, text: str) -> set[tuple[str, ...]]:
        tokens = self._norm_tokens(text)
        if len(tokens) < self.ngram_size:
            return {tuple(tokens)} if tokens else set()
        return {
            tuple(tokens[i : i + self.ngram_size])
            for i in range(len(tokens) - self.ngram_size + 1)
        }
