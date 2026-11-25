"""Runnable example: run a small local deterministic eval suite."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvalCase:
    """Minimal local evaluation case."""

    case_id: str
    output: str
    expected_substring: str


def evaluate_cases(cases: list[EvalCase]) -> tuple[int, int]:
    """Return (passed, total) count for local deterministic checks."""
    passed = sum(1 for c in cases if c.expected_substring in c.output)
    return passed, len(cases)


def main() -> None:
    """Run a 2-case local smoke evaluation."""
    cases = [
        EvalCase("c1", "฿1,234.50 (พ.ศ. 2569)", "฿1,234.50"),
        EvalCase("c2", "Stripe runs in mode: ro by default", "mode: ro"),
    ]
    passed, total = evaluate_cases(cases)
    print(f"Local eval passed: {passed}/{total}")
    if passed != total:
        raise RuntimeError(f"Expected {total} passing cases, got {passed}")


if __name__ == "__main__":
    main()
