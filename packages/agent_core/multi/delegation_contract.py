"""Subagent delegation contract validator for output schema, budget, and time."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from packages.contracts.multi import DelegationContract


@dataclass(frozen=True, slots=True)
class ContractValidationResult:
    """Outcome of validating a subagent output against its DelegationContract."""

    valid: bool
    needs_revision: bool
    missing_keys: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class DelegationContractValidator:
    """Validates subagent outputs, budget adherence, and timeout compliance."""

    @staticmethod
    def validate_output(
        *,
        contract: DelegationContract,
        output: Any,
        expected_types: dict[str, type[Any]] | None = None,
        spent_usd: Decimal = Decimal("0"),
        elapsed_seconds: float = 0.0,
    ) -> ContractValidationResult:
        """Verify output matches required keys, types, budget, and timeout."""
        errors: list[str] = []
        missing: list[str] = []

        if not isinstance(output, dict):
            errors.append("Output must be a dictionary matching required schema.")
            return ContractValidationResult(
                valid=False,
                needs_revision=True,
                missing_keys=list(contract.required_output_keys),
                errors=errors,
            )

        for key in contract.required_output_keys:
            if key not in output or output[key] is None:
                missing.append(key)

        if missing:
            errors.append(f"Missing required output keys: {', '.join(missing)}.")

        if expected_types:
            for key, expected_type in expected_types.items():
                if key in output and output[key] is not None:
                    if not isinstance(output[key], expected_type):
                        errors.append(
                            f"Key {key!r} expected {expected_type.__name__}, "
                            f"got {type(output[key]).__name__}."
                        )

        if spent_usd > contract.budget_usd:
            errors.append(
                f"Spent {spent_usd} exceeds contract budget {contract.budget_usd}."
            )
        if elapsed_seconds > contract.timeout_seconds:
            errors.append(
                f"Elapsed {elapsed_seconds:.1f}s > timeout {contract.timeout_seconds}s."
            )

        is_valid = len(errors) == 0
        needs_revision = bool(
            missing or any("expected" in e or "dictionary" in e for e in errors)
        )
        return ContractValidationResult(
            valid=is_valid,
            needs_revision=needs_revision,
            missing_keys=missing,
            errors=errors,
        )


__all__ = ["ContractValidationResult", "DelegationContractValidator"]
