"""Thai formal document generation shared validators, disclaimer, and templates.

Callers: packages/thai/forms/engine.py, forms/templates/*/render.py, and tools.
Constraints: Rank-2 pure library (no docgen/db/security/tools/apps imports).
"""

from __future__ import annotations

from packages.thai.forms.disclaimer import (
    DISCLAIMER_TH,
    ensure_disclaimer,
    has_disclaimer,
)
from packages.thai.forms.validators import (
    FormValidationResult,
    ValidationIssue,
    validate_form_data,
    validate_tax_id,
    validate_thai_id_checksum,
)

__all__ = [
    "DISCLAIMER_TH",
    "FormValidationResult",
    "ValidationIssue",
    "ensure_disclaimer",
    "has_disclaimer",
    "validate_form_data",
    "validate_tax_id",
    "validate_thai_id_checksum",
]
