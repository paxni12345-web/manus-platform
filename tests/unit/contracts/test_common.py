"""Unit tests for ULID IDs, UtcDateTime, Decimal Money, and pagination contracts.

Target: packages/contracts/common.py.
Constraints: Verifies monotonic ULID sortability and strict rejection of float Money.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, cast

import pytest
from pydantic import BaseModel, ValidationError

from packages.contracts.common import (
    Money,
    Page,
    PageParams,
    TaskId,
    UserId,
    UtcDateTime,
    is_valid_ulid,
    new_api_key_id,
    new_approval_id,
    new_event_id,
    new_file_id,
    new_message_id,
    new_sandbox_id,
    new_step_id,
    new_task_id,
    new_ulid,
    new_user_id,
    utc_now,
    validate_ulid,
)


class _MoneyHolder(BaseModel):
    amount: Money


class _TimeHolder(BaseModel):
    ts: UtcDateTime


def test_ulid_generators_produce_sortable_26_char_ids() -> None:
    """Sequential ULIDs must be 26 chars and lexicographically sortable."""
    ids = [new_ulid() for _ in range(10)]
    assert all(len(item) == 26 and is_valid_ulid(item) for item in ids)
    assert ids == sorted(ids)
    assert len(set(ids)) == 10


def test_typed_id_helpers_return_valid_ulids() -> None:
    """Every domain ID generator produces a valid 26-char ULID."""
    generated: list[str] = [
        new_user_id(),
        new_task_id(),
        new_message_id(),
        new_step_id(),
        new_event_id(),
        new_file_id(),
        new_sandbox_id(),
        new_approval_id(),
        new_api_key_id(),
    ]
    assert all(is_valid_ulid(item) for item in generated)
    assert isinstance(TaskId(generated[1]), str)
    assert isinstance(UserId(generated[0]), str)


@pytest.mark.parametrize("bad_id", ["short", "0" * 25, "0" * 27, "I" * 26])
def test_validate_ulid_rejects_malformed_values(bad_id: str) -> None:
    """validate_ulid rejects incorrect lengths and excluded Crockford characters."""
    assert is_valid_ulid(bad_id) is False
    with pytest.raises(ValueError):
        validate_ulid(bad_id)


def test_money_accepts_decimal_int_and_string() -> None:
    """Money accepts Decimal, int, and decimal strings without precision loss."""
    assert _MoneyHolder(amount=Decimal("1.250000")).amount == Decimal("1.250000")
    assert _MoneyHolder(amount=cast(Any, 5)).amount == Decimal(5)
    assert _MoneyHolder(amount=cast(Any, "0.000123")).amount == Decimal("0.000123")
    loaded = _MoneyHolder.model_validate_json('{"amount": "12.34"}')
    assert loaded.amount == Decimal("12.34")


@pytest.mark.parametrize(
    "bad_amount",
    [0.1, 1.0, True, False, Decimal("-0.01"), -1, Decimal("1.1234567"), "NaN"],
)
def test_money_rejects_float_bool_negative_and_excess_precision(
    bad_amount: object,
) -> None:
    """Money must reject float, bool, negative numbers, and >6 decimal places."""
    with pytest.raises(ValidationError):
        _MoneyHolder(amount=bad_amount)  # type: ignore[arg-type]


def test_money_rejects_float_in_json_payload() -> None:
    """Money rejects JSON floating-point literals when validating JSON text."""
    with pytest.raises(ValidationError):
        _MoneyHolder.model_validate_json('{"amount": 0.25}')


def test_utc_datetime_rejects_naive_and_normalizes_offset_to_utc() -> None:
    """UtcDateTime rejects naive datetimes and converts aware offsets to UTC."""
    with pytest.raises(ValidationError):
        _TimeHolder(ts=datetime(2026, 1, 1, 12, 0, 0))

    bangkok_tz = timezone(timedelta(hours=7))
    aware = datetime(2026, 1, 1, 12, 0, 0, tzinfo=bangkok_tz)
    holder = _TimeHolder(ts=aware)
    assert holder.ts.tzinfo == UTC
    assert holder.ts.hour == 5
    assert utc_now().tzinfo == UTC


def test_page_params_and_generic_page_round_trip() -> None:
    """PageParams enforces 1..100 limit and Page serializes items cleanly."""
    params = PageParams()
    assert params.limit == 20
    assert params.cursor is None
    with pytest.raises(ValidationError):
        PageParams(limit=0)
    with pytest.raises(ValidationError):
        PageParams(limit=101)

    page: Page[str] = Page(items=["a", "b"], next_cursor="cur_2", has_more=True)
    reloaded = Page[str].model_validate_json(page.model_dump_json())
    assert reloaded == page
