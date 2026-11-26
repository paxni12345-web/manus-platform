"""Unit tests for inter-annotator agreement and Cohen's kappa."""

from __future__ import annotations

import pytest

from packages.mlops.labeling.agreement import cohens_kappa, observed_agreement


def test_cohens_kappa_exact_and_chance_cases() -> None:
    a = ("success", "success", "failure", "failure", "success")
    b = ("success", "success", "failure", "failure", "success")
    assert observed_agreement(a, b) == pytest.approx(1.0)
    assert cohens_kappa(a, b) == pytest.approx(1.0)

    # Known textbook example: 20 items, (yes,yes)=10, (yes,no)=2, (no,yes)=3, (no,no)=5
    # p_o = 15/20 = 0.75; p_a_yes=12/20=0.6, p_b_yes=13/20=0.65 -> p_e=0.39+0.14=0.53
    # kappa = (0.75 - 0.53) / (1 - 0.53) = 0.22 / 0.47
    ann_a = tuple(["yes"] * 12 + ["no"] * 8)
    ann_b = tuple(["yes"] * 10 + ["no"] * 2 + ["yes"] * 3 + ["no"] * 5)
    assert cohens_kappa(ann_a, ann_b) == pytest.approx(0.22 / 0.47, abs=1e-6)
