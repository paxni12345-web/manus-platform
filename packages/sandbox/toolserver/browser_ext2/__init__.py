"""Browser Ext2 resilience layer public exports.

Callers: sandbox toolserver routers/services and unit tests.
Constraints: ADR-003 compliant (no db/secrets/agent_core/apps); no Playwright.
"""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.action_verifier import (
    ActionExpectation,
    VerificationResult,
    verify_action,
)
from packages.sandbox.toolserver.browser_ext2.canvas_app_bridge import (
    CanvasAction,
    CanvasGridGeometry,
    FakeCanvasSpreadsheet,
    cell_center_xy,
    parse_cell_ref,
    plan_cell_edit,
)
from packages.sandbox.toolserver.browser_ext2.download_manager import (
    DownloadInspection,
    inspect_download,
    normalize_filename,
)
from packages.sandbox.toolserver.browser_ext2.element_resolver import (
    ElementQuery,
    ResolvedCandidate,
    resolve_element,
)
from packages.sandbox.toolserver.browser_ext2.frame_walker import (
    FrameMatch,
    FrameNode,
    find_elements_across_frames,
    walk_frames,
)
from packages.sandbox.toolserver.browser_ext2.handoff_triggers import (
    HandoffCategory,
    HandoffDecision,
    detect_handoff_trigger,
)
from packages.sandbox.toolserver.browser_ext2.input_thai import (
    ThaiInputPlan,
    normalize_thai,
    prepare_thai_input,
    split_thai_clusters,
    verify_thai_roundtrip,
)
from packages.sandbox.toolserver.browser_ext2.overlay_dismisser import (
    OverlayCandidate,
    OverlayDismissResult,
    dismiss_safe_overlays,
    inspect_overlays,
)
from packages.sandbox.toolserver.browser_ext2.pdf_in_browser import (
    PdfViewerInfo,
    extract_pdf_bytes_text,
    inspect_pdf_viewer,
)
from packages.sandbox.toolserver.browser_ext2.perception_fusion import (
    BoundingBox,
    ElementNode,
    FusedPage,
    fuse_page,
)
from packages.sandbox.toolserver.browser_ext2.rate_politeness import (
    AcquireDecision,
    DomainPolicy,
    RateLimiter,
    parse_robots_txt,
)
from packages.sandbox.toolserver.browser_ext2.retry_strategies import (
    RetryAttempt,
    RetryOutcome,
    RetryStrategy,
    execute_retry_strategies,
)
from packages.sandbox.toolserver.browser_ext2.session_persistence import (
    BrowserProfile,
    SessionDecryptionError,
    SessionStore,
)
from packages.sandbox.toolserver.browser_ext2.site_memory import (
    SiteKnowledge,
    SiteMemory,
)
from packages.sandbox.toolserver.browser_ext2.stability_wait import (
    StabilityConfig,
    StabilityProbe,
    StabilityResult,
    wait_until_stable,
)
from packages.sandbox.toolserver.browser_ext2.table_extractor import (
    ExtractedTable,
    extract_div_grid,
    extract_html_tables,
    merge_virtualized_windows,
)
from packages.sandbox.toolserver.browser_ext2.trace_capture import (
    ReplayReport,
    TraceRecorder,
    TraceStep,
)
from packages.sandbox.toolserver.browser_ext2.upload_manager import (
    UploadMechanism,
    UploadPlan,
    prepare_upload,
    validate_workspace_path,
)

__all__ = [
    "AcquireDecision",
    "ActionExpectation",
    "BoundingBox",
    "BrowserProfile",
    "CanvasAction",
    "CanvasGridGeometry",
    "DomainPolicy",
    "DownloadInspection",
    "ElementNode",
    "ElementQuery",
    "ExtractedTable",
    "FakeCanvasSpreadsheet",
    "FrameMatch",
    "FrameNode",
    "FusedPage",
    "HandoffCategory",
    "HandoffDecision",
    "OverlayCandidate",
    "OverlayDismissResult",
    "PdfViewerInfo",
    "RateLimiter",
    "ReplayReport",
    "ResolvedCandidate",
    "RetryAttempt",
    "RetryOutcome",
    "RetryStrategy",
    "SessionDecryptionError",
    "SessionStore",
    "SiteKnowledge",
    "SiteMemory",
    "StabilityConfig",
    "StabilityProbe",
    "StabilityResult",
    "ThaiInputPlan",
    "TraceRecorder",
    "TraceStep",
    "UploadMechanism",
    "UploadPlan",
    "VerificationResult",
    "cell_center_xy",
    "detect_handoff_trigger",
    "dismiss_safe_overlays",
    "execute_retry_strategies",
    "extract_div_grid",
    "extract_html_tables",
    "extract_pdf_bytes_text",
    "find_elements_across_frames",
    "fuse_page",
    "inspect_download",
    "inspect_overlays",
    "inspect_pdf_viewer",
    "merge_virtualized_windows",
    "normalize_filename",
    "normalize_thai",
    "parse_cell_ref",
    "parse_robots_txt",
    "plan_cell_edit",
    "prepare_thai_input",
    "prepare_upload",
    "resolve_element",
    "split_thai_clusters",
    "validate_workspace_path",
    "verify_action",
    "verify_thai_roundtrip",
    "wait_until_stable",
    "walk_frames",
]
