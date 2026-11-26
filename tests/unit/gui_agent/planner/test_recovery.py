"""Unit tests for RecoveryPlanner preserving unsaved work."""

from __future__ import annotations

from packages.gui_agent.planner.recovery import RecoveryPlanner, RecoveryStrategy


def test_recovery_never_destroys_unsaved_work() -> None:
    planner = RecoveryPlanner()

    unsaved = planner.plan_recovery(
        ocr_text=(
            "Do you want to save changes to Untitled.docx? Don't Save / Cancel / Save"
        ),
        window_title="LibreOffice Writer",
        app_name="libreoffice",
        attempt=2,
    )
    assert unsaved.strategy == RecoveryStrategy.save_prompt_abort
    assert unsaved.actions == ()
    assert unsaved.preserves_unsaved_work is True

    modal = planner.plan_recovery(
        ocr_text="Network tooltip",
        app_name="firefox",
        attempt=0,
    )
    assert modal.strategy == RecoveryStrategy.dismiss_dialog
    assert len(modal.actions) == 1
