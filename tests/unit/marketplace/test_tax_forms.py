"""Unit tests for creator tax form store ensuring no raw tax IDs are persisted."""

from __future__ import annotations

import pytest

from packages.marketplace.tax_forms import (
    RawTaxIdRejectedError,
    TaxFormService,
    TaxFormStatus,
)


def test_stores_provider_ref_only_and_rejects_raw_tax_ids() -> None:
    svc = TaxFormService()
    rec = svc.upsert_status(
        creator_id="creator-1",
        provider="stripe_tax",
        provider_form_ref="taxform_tok_9f8a7b",
        form_type="W-8BEN",
        status=TaxFormStatus.verified,
    )
    assert svc.is_verified("creator-1") is True
    assert rec.provider_form_ref == "taxform_tok_9f8a7b"

    for raw_id in ("123-45-6789", "1100501234567", "12-3456789"):
        with pytest.raises(RawTaxIdRejectedError):
            svc.upsert_status(
                creator_id="creator-2",
                provider="stripe_tax",
                provider_form_ref=raw_id,
                form_type="W-9",
                status=TaxFormStatus.pending_verification,
            )
    assert svc.get_status("creator-2") is None
