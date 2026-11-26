"""Unit tests for teacher-student distillation ToS enforcement."""

from __future__ import annotations

import pytest

from packages.mlops.training.distill.teacher_student import (
    ProviderTosPolicy,
    TeacherStudentDistiller,
    TosViolationError,
)


@pytest.mark.unit
def test_teacher_student_checks_provider_tos_before_enabling() -> None:
    forbidden = ProviderTosPolicy(provider="proprietary_api", allows_distillation=False)
    with pytest.raises(TosViolationError, match="forbids distillation"):
        TeacherStudentDistiller(forbidden)

    allowed = ProviderTosPolicy(provider="open_weights_host", allows_distillation=True)
    distiller = TeacherStudentDistiller(allowed)
    samples = distiller.generate_dataset(
        ["q1", "q2"],
        teacher_fn=lambda q: f"answer:{q}",
    )
    assert len(samples) == 2
    assert samples[0].teacher_provider == "open_weights_host"
