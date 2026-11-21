"""Declarative ChartSpec model and field-level validation.

Callers: docgen/charts/render_{matplotlib,plotly}, tools/chart_create.
Constraints: Enforces non-empty series, matching label lengths, and valid chart type.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ChartType = Literal["bar", "line", "pie", "scatter", "area"]


class ChartSeriesSpec(BaseModel):
    """Single data series within a ChartSpec."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    values: list[float] = Field(min_length=1)


class ChartSpec(BaseModel):
    """Declarative chart specification."""

    model_config = ConfigDict(extra="forbid")

    type: ChartType
    title: str = Field(min_length=1)
    labels: list[str] = Field(min_length=1)
    series: list[ChartSeriesSpec] = Field(min_length=1)
    x_label: str = ""
    y_label: str = ""
    theme: str = "clean-light"
    palette: str = "okabe-ito"
    width: int = Field(default=800, ge=200, le=3840)
    height: int = Field(default=480, ge=150, le=2160)

    @model_validator(mode="after")
    def _check_lengths(self) -> ChartSpec:
        expected = len(self.labels)
        for idx, ser in enumerate(self.series):
            if len(ser.values) != expected:
                raise ValueError(
                    f"series[{idx}].values length ({len(ser.values)}) "
                    f"must match labels length ({expected})"
                )
        return self


def validate_chart_spec(raw: ChartSpec | Mapping[str, Any]) -> ChartSpec:
    """Validate and coerce raw chart specification into ChartSpec."""
    if isinstance(raw, ChartSpec):
        return raw
    return ChartSpec.model_validate(raw)
