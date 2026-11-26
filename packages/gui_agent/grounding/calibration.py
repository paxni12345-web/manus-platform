"""Grounder offset/scale calibration per GUI environment."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.gui_agent.grounding.base import Target


class CalibrationSample(BaseModel):
    """Observed vs. expected click coordinate pair from a calibration target."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    expected_x: int = Field(ge=0, le=7680)
    expected_y: int = Field(ge=0, le=4320)
    observed_x: int = Field(ge=0, le=7680)
    observed_y: int = Field(ge=0, le=4320)


class CalibrationProfile(BaseModel):
    """Learned linear scale and offset compensation for a grounder."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    scale_x: float = 1.0
    scale_y: float = 1.0
    offset_x: float = 0.0
    offset_y: float = 0.0


class GrounderCalibrator:
    """Fits and applies coordinate compensation for a grounder."""

    def fit(self, samples: list[CalibrationSample]) -> CalibrationProfile:
        """Estimate offset compensation from calibration samples."""
        if not samples:
            return CalibrationProfile()
        dx = sum(s.expected_x - s.observed_x for s in samples) / len(samples)
        dy = sum(s.expected_y - s.observed_y for s in samples) / len(samples)
        return CalibrationProfile(offset_x=dx, offset_y=dy)

    def apply(
        self,
        target: Target,
        profile: CalibrationProfile,
        max_width: int = 7680,
        max_height: int = 4320,
    ) -> Target:
        """Adjust `target` coordinates using `profile` within screen bounds."""
        nx = max(
            0, min(max_width, round(target.x * profile.scale_x + profile.offset_x))
        )
        ny = max(
            0, min(max_height, round(target.y * profile.scale_y + profile.offset_y))
        )
        return Target(
            ref=target.ref,
            x=nx,
            y=ny,
            bounds=target.bounds,
            confidence=target.confidence,
            source=f"{target.source}+calibrated",
        )


__all__ = ["CalibrationProfile", "CalibrationSample", "GrounderCalibrator"]
