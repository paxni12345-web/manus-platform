"""Unit tests for Decontaminator."""

from __future__ import annotations

from packages.mlops.datasets.decontaminate import Decontaminator


def test_eval_examples_never_leak_into_train() -> None:
    decontam = Decontaminator(ngram_size=4)
    eval_texts = ("Calculate withholding tax for Thai corporate services",)
    train_items = (
        "Calculate withholding tax for Thai corporate services",
        "Please calculate withholding tax for Thai corporate services today",
        "Draft an appointment email in English",
    )
    report = decontam.decontaminate(train_items, eval_texts, text_fn=lambda s: s)
    assert report.removed_count == 2
    assert report.clean_items == ("Draft an appointment email in English",)
