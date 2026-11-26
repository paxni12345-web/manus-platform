"""GUI perception modules for screenshot, a11y, OCR, SoM, diff, and masking."""

from __future__ import annotations

from packages.gui_agent.perception.a11y_tree import A11yTreeReader
from packages.gui_agent.perception.diff import ScreenDiffResult, compute_screen_diff
from packages.gui_agent.perception.masking import MaskingResult, SensitiveRegionMasker
from packages.gui_agent.perception.ocr import ThaiEnglishOcrReader
from packages.gui_agent.perception.screenshot import (
    CapturedScreen,
    ScreenshotCapturer,
)
from packages.gui_agent.perception.set_of_marks import (
    MarkAnnotation,
    SetOfMarksAnnotator,
    SetOfMarksResult,
)
from packages.gui_agent.perception.ui_detector import DetectedUiElement, UiDetector
from packages.gui_agent.perception.window_manager import WindowManager

__all__ = [
    "A11yTreeReader",
    "CapturedScreen",
    "DetectedUiElement",
    "MarkAnnotation",
    "MaskingResult",
    "ScreenDiffResult",
    "ScreenshotCapturer",
    "SensitiveRegionMasker",
    "SetOfMarksAnnotator",
    "SetOfMarksResult",
    "ThaiEnglishOcrReader",
    "UiDetector",
    "WindowManager",
    "compute_screen_diff",
]
