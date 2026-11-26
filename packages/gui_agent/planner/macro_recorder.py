"""Macro recorder capturing successful GUI action sequences with variables."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import new_ulid
from packages.contracts.gui import GuiActionSpec


class MacroStep(BaseModel):
    """Single parameterized step in a recorded GUI macro."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    action: GuiActionSpec
    expected_ocr: str = ""
    variable_key: str | None = None


class GuiMacro(BaseModel):
    """Reusable parameterized GUI macro."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    macro_id: str = Field(default_factory=new_ulid)
    name: str
    steps: tuple[MacroStep, ...]
    variables: tuple[str, ...] = ()


class MacroRecorder:
    """Records successful GUI steps and parameterizes variable inputs."""

    def __init__(self) -> None:
        self._steps: list[MacroStep] = []
        self._variables: list[str] = []

    def record_step(
        self,
        action: GuiActionSpec,
        *,
        ok: bool,
        expected_ocr: str = "",
        variable_key: str | None = None,
    ) -> bool:
        """Record a step if ok=True; failed steps are excluded from macros."""
        if not ok:
            return False
        recorded_action = action
        if variable_key is not None:
            if variable_key not in self._variables:
                self._variables.append(variable_key)
            recorded_action = action.model_copy(
                update={"text": f"{{{{{variable_key}}}}}"}
            )
        self._steps.append(
            MacroStep(
                action=recorded_action,
                expected_ocr=expected_ocr,
                variable_key=variable_key,
            )
        )
        return True

    def finalize(self, name: str) -> GuiMacro:
        """Build an immutable GuiMacro from recorded steps."""
        return GuiMacro(
            name=name,
            steps=tuple(self._steps),
            variables=tuple(self._variables),
        )

    def clear(self) -> None:
        """Reset recorder state."""
        self._steps.clear()
        self._variables.clear()
