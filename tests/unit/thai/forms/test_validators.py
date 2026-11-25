"""Unit tests for packages.thai.forms.validators."""

from __future__ import annotations

from packages.thai.forms.validators import validate_form_data


def test_validate_form_data_flags_missing_and_invalid_fields() -> None:
    res = validate_form_data(
        ["company_name", "tax_id"],
        {"company_name": "", "tax_id": "1234567890123", "amount": "-10"},
        tax_id_fields=["tax_id"],
        amount_fields=["amount"],
    )
    assert res.valid is False
    fields = {issue.field: issue.code for issue in res.issues}
    assert fields["company_name"] == "missing_required"
    assert fields["tax_id"] == "invalid_tax_id"
    assert fields["amount"] == "negative_amount"
