"""Upload manager enforcing /workspace path jail across input/drag-drop/chooser.

Callers: browser_ext2 file_upload_dialog pattern.
Constraints: ADR-003 compliant; strictly rejects paths outside workspace root.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from bs4 import BeautifulSoup


class UploadMechanism(StrEnum):
    """Supported browser upload mechanisms."""

    FILE_INPUT = "file_input"
    DRAG_DROP = "drag_drop"
    FILE_CHOOSER = "file_chooser"


@dataclass(frozen=True, slots=True)
class UploadPlan:
    """Validated upload plan bound to a workspace-confined file."""

    allowed: bool
    mechanism: UploadMechanism
    selector: str
    resolved_path: Path | None
    reason: str


def validate_workspace_path(
    file_path: str | Path,
    *,
    workspace_root: Path = Path("/workspace"),
) -> Path | None:
    """Resolve file_path and return it only if it resides inside workspace_root."""
    root = workspace_root.resolve()
    raw = Path(file_path)
    candidate = raw.resolve() if raw.is_absolute() else (root / raw).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if not candidate.exists() or not candidate.is_file():
        return None
    return candidate


def detect_upload_target(html: str) -> tuple[UploadMechanism, str] | None:
    """Detect the best upload target selector and mechanism in HTML."""
    soup = BeautifulSoup(html, "html.parser")
    file_input = soup.find("input", {"type": "file"})
    if file_input is not None:
        sel = f"#{file_input['id']}" if file_input.get("id") else "input[type='file']"
        return (UploadMechanism.FILE_INPUT, sel)

    for tag in soup.find_all(True):
        attrs_str = " ".join(
            [
                str(tag.get("id", "")),
                " ".join(tag.get("class") or ()),
                str(tag.get("ondrop", "")),
            ]
        ).lower()
        if (
            "dropzone" in attrs_str
            or "drag-drop" in attrs_str
            or tag.has_attr("ondrop")
        ):
            sel = f"#{tag['id']}" if tag.get("id") else tag.name
            return (UploadMechanism.DRAG_DROP, sel)

    for btn in soup.find_all(["button", "a"]):
        if "upload" in btn.get_text(" ", strip=True).lower():
            sel = f"#{btn['id']}" if btn.get("id") else btn.name
            return (UploadMechanism.FILE_CHOOSER, sel)

    return None


def prepare_upload(
    html: str,
    file_path: str | Path,
    *,
    workspace_root: Path = Path("/workspace"),
) -> UploadPlan:
    """Validate that file_path is inside workspace_root and locate upload target."""
    resolved = validate_workspace_path(file_path, workspace_root=workspace_root)
    if resolved is None:
        return UploadPlan(
            allowed=False,
            mechanism=UploadMechanism.FILE_INPUT,
            selector="",
            resolved_path=None,
            reason="path_outside_workspace_or_missing",
        )

    target = detect_upload_target(html)
    if target is None:
        return UploadPlan(
            allowed=False,
            mechanism=UploadMechanism.FILE_INPUT,
            selector="",
            resolved_path=resolved,
            reason="no_upload_target_found",
        )

    mechanism, selector = target
    return UploadPlan(
        allowed=True,
        mechanism=mechanism,
        selector=selector,
        resolved_path=resolved,
        reason="ok",
    )
