"""User-grouped deterministic train/val/test splitter preventing user leakage."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DatasetSplits[T]:
    """Disjoint train, validation, and test splits."""

    train: tuple[T, ...]
    val: tuple[T, ...]
    test: tuple[T, ...]


class UserGroupedSplitter:
    """Splits items so all items from one user/owner_hash land in the same split."""

    def __init__(
        self,
        *,
        train_ratio: float = 0.8,
        val_ratio: float = 0.1,
        test_ratio: float = 0.1,
        seed: int = 42,
    ) -> None:
        total = train_ratio + val_ratio + test_ratio
        if abs(total - 1.0) > 1e-6:
            raise ValueError("Split ratios must sum to 1.0")
        self._train_ratio = train_ratio
        self._val_ratio = val_ratio
        self._seed = seed

    def split[T](
        self,
        items: tuple[T, ...],
        *,
        group_fn: Callable[[T], str],
    ) -> DatasetSplits[T]:
        """Assign each group deterministically to train, val, or test."""
        train: list[T] = []
        val: list[T] = []
        test: list[T] = []

        for item in items:
            group_key = group_fn(item)
            bucket = self._bucket(group_key)
            if bucket < self._train_ratio:
                train.append(item)
            elif bucket < self._train_ratio + self._val_ratio:
                val.append(item)
            else:
                test.append(item)

        return DatasetSplits(train=tuple(train), val=tuple(val), test=tuple(test))

    def _bucket(self, group_key: str) -> float:
        raw = f"{self._seed}:{group_key}".encode()
        digest = hashlib.sha256(raw).digest()
        val = int.from_bytes(digest[:8], "big")
        return val / float(1 << 64)
