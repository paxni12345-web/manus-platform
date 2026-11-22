"""Security detectors for hidden text, unicode, injection, and exfiltration."""

from __future__ import annotations

from packages.security.ext2.detectors.exfil_egress import (
    EgressScanResult,
    scan_egress_content,
)
from packages.security.ext2.detectors.hidden_text import (
    HiddenTextFinding,
    HiddenTextResult,
    detect_hidden_text,
)
from packages.security.ext2.detectors.image_text import (
    ImageScanResult,
    OcrPort,
    scan_image_for_injection,
)
from packages.security.ext2.detectors.instruction_like import (
    InstructionScanResult,
    detect_instruction_like,
)
from packages.security.ext2.detectors.markdown_exfil import (
    MarkdownExfilResult,
    detect_markdown_exfil,
)
from packages.security.ext2.detectors.memory_poisoning import (
    MemoryPoisonResult,
    detect_memory_poisoning,
)
from packages.security.ext2.detectors.privilege_escalation import (
    PrivilegeEscalationResult,
    detect_privilege_escalation,
)
from packages.security.ext2.detectors.tool_arg_anomaly import (
    AnomalyResult,
    ToolBaseline,
    detect_arg_anomaly,
)
from packages.security.ext2.detectors.tool_description_poison import (
    ToolPoisonResult,
    detect_tool_description_poison,
)
from packages.security.ext2.detectors.unicode_tricks import (
    UnicodeTrickFinding,
    UnicodeTrickResult,
    detect_unicode_tricks,
)

__all__ = [
    "AnomalyResult",
    "EgressScanResult",
    "HiddenTextFinding",
    "HiddenTextResult",
    "ImageScanResult",
    "InstructionScanResult",
    "MarkdownExfilResult",
    "MemoryPoisonResult",
    "OcrPort",
    "PrivilegeEscalationResult",
    "ToolBaseline",
    "ToolPoisonResult",
    "UnicodeTrickFinding",
    "UnicodeTrickResult",
    "detect_arg_anomaly",
    "detect_hidden_text",
    "detect_instruction_like",
    "detect_markdown_exfil",
    "detect_memory_poisoning",
    "detect_privilege_escalation",
    "detect_tool_description_poison",
    "detect_unicode_tricks",
    "scan_egress_content",
    "scan_image_for_injection",
]
