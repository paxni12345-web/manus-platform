"""Unit tests for synthetic fixture generator ensuring zero real user data."""

from __future__ import annotations

from packages.mlops.synth.fixture_gen import (
    FixtureGenerator,
    contains_real_user_data,
)


def test_generated_fixtures_contain_no_real_user_data() -> None:
    gen = FixtureGenerator()
    page = gen.generate_mock_webpage("sim-form", "Synthetic Form", ("query", "region"))
    csv_fix = gen.generate_csv_fixture("sim-users", rows=5)

    assert page.is_synthetic is True
    assert csv_fix.is_synthetic is True
    assert contains_real_user_data(page.content) is False
    assert contains_real_user_data(csv_fix.content) is False
    assert "@example.invalid" in csv_fix.content


def test_real_pii_detector_flags_real_email_and_thai_id() -> None:
    assert contains_real_user_data("alice@company.com") is True
    assert contains_real_user_data("1100200300401") is True
    assert contains_real_user_data("0812345678") is True
