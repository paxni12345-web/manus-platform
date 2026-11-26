"""Teacher-student distillation with mandatory provider ToS verification."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass


class TosViolationError(PermissionError):
    """Raised when attempting distillation with a provider whose ToS forbids it."""


@dataclass(frozen=True, slots=True)
class ProviderTosPolicy:
    """Provider Terms-of-Service policy for synthetic distillation."""

    provider: str
    allows_distillation: bool
    tos_version: str = "2025-01"


@dataclass(frozen=True, slots=True)
class DistillationSample:
    """Verified teacher-generated training pair for student fine-tuning."""

    prompt: str
    teacher_response: str
    teacher_provider: str


class TeacherStudentDistiller:
    """Generates student training data only after verifying provider ToS."""

    def __init__(self, policy: ProviderTosPolicy) -> None:
        if not policy.allows_distillation:
            raise TosViolationError(
                f"Provider {policy.provider!r} ToS ({policy.tos_version}) "
                "forbids distillation."
            )
        self._policy = policy

    @property
    def policy(self) -> ProviderTosPolicy:
        """Return the validated provider ToS policy."""
        return self._policy

    def generate_dataset(
        self,
        prompts: Sequence[str],
        teacher_fn: Callable[[str], str],
    ) -> tuple[DistillationSample, ...]:
        """Generate teacher responses for `prompts` under an approved ToS."""
        return tuple(
            DistillationSample(
                prompt=p,
                teacher_response=teacher_fn(p),
                teacher_provider=self._policy.provider,
            )
            for p in prompts
        )
