"""Unit tests for UserGroupedSplitter."""

from __future__ import annotations

from packages.mlops.datasets.splitter import UserGroupedSplitter


def test_single_user_never_appears_in_multiple_splits() -> None:
    splitter = UserGroupedSplitter(
        train_ratio=0.6, val_ratio=0.2, test_ratio=0.2, seed=7
    )
    items = tuple((f"user-{i % 10}", f"row-{i}") for i in range(100))
    splits = splitter.split(items, group_fn=lambda x: x[0])

    train_users = {u for u, _ in splits.train}
    val_users = {u for u, _ in splits.val}
    test_users = {u for u, _ in splits.test}

    assert train_users.isdisjoint(val_users)
    assert train_users.isdisjoint(test_users)
    assert val_users.isdisjoint(test_users)
    assert len(splits.train) + len(splits.val) + len(splits.test) == 100
