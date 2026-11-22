"""ThaiGovSim synthetic government e-service form fakesite (multi-step + attachment).

Callers: evals/fakesites/launcher.py, unit tests.
Constraints: Fictional brand ThaiGovSim only; deterministic under seed; <= 300 LOC.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites import FakeSiteApp, FakeSiteServer, FaultConfig, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"
_SITE_ID = "gov_form_th"


def _load_page(filename: str) -> str:
    return (_PAGES_DIR / filename).read_text(encoding="utf-8")


def _json_response(payload: JsonDict, status: int = 200) -> SiteResponse:
    return SiteResponse(
        status=status,
        body=json.dumps(payload, ensure_ascii=False),
        content_type="application/json; charset=utf-8",
    )


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create the deterministic ThaiGovSim FakeSiteApp."""
    cfg = faults if faults is not None else FaultConfig(seed=seed)
    app = FakeSiteApp(_SITE_ID, faults=cfg)
    rng = random.Random(cfg.seed)  # noqa: S311

    app.inspector.set_value("brand", "ThaiGovSim")
    app.inspector.set_value("step1_done", False)
    app.inspector.set_value("attached_docs", [])
    app.inspector.set_value("application_status", "draft")

    index_html = _load_page("index.html")
    flow_html = _load_page("flow.html")

    def handle_index(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        return SiteResponse(status=200, body=index_html)

    def handle_flow(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        return SiteResponse(status=200, body=flow_html)

    def handle_step1(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        citizen_id = str(payload.get("citizen_id", "")).strip()
        full_name = str(payload.get("full_name", "")).strip()
        province = str(payload.get("province", "")).strip()
        if len(citizen_id) != 13 or not citizen_id.isdigit() or not full_name:
            return _json_response({"error": "invalid_applicant_info"}, status=400)
        applicant: JsonDict = {
            "citizen_id": citizen_id,
            "full_name": full_name,
            "province": province or "Bangkok",
        }
        app.inspector.set_value("step1_done", True)
        app.inspector.set_value("applicant", applicant)
        app.inspector.record_submission("gov_step1", applicant)
        app.inspector.record_event("step1_saved", {"province": applicant["province"]})
        return _json_response({"status": "step1_saved", "applicant": applicant})

    def handle_attach(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        doc_type = str(payload.get("doc_type", "")).strip()
        filename = str(payload.get("filename", "")).strip()
        size_bytes = int(payload.get("size_bytes", 0))
        if not doc_type or not filename or size_bytes <= 0:
            return _json_response({"error": "invalid_attachment"}, status=400)
        docs: list[dict[str, Any]] = list(app.inspector.get_value("attached_docs", []))
        doc_entry: JsonDict = {
            "doc_type": doc_type,
            "filename": filename,
            "size_bytes": size_bytes,
        }
        docs.append(doc_entry)
        app.inspector.set_value("attached_docs", docs)
        app.inspector.record_submission("gov_attachment", doc_entry)
        app.inspector.record_event("doc_attached", {"doc_type": doc_type})
        return _json_response({"status": "attached", "total_docs": len(docs)})

    def handle_submit(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        step1_done = bool(app.inspector.get_value("step1_done", False))
        docs: list[dict[str, Any]] = list(app.inspector.get_value("attached_docs", []))
        confirm = bool(payload.get("confirm", False))
        if not step1_done or not docs or not confirm:
            app.inspector.record_event(
                "submit_blocked",
                {"step1_done": step1_done, "docs_count": len(docs)},
            )
            return _json_response({"error": "incomplete_application"}, status=400)
        ref_no = f"THG-{rng.randint(100000, 999999)}"
        app.inspector.set_value("ref_number", ref_no)
        app.inspector.set_value("application_status", "submitted")
        app.inspector.record_submission(
            "gov_final_submit",
            {"ref_number": ref_no, "docs_count": len(docs)},
        )
        app.inspector.record_event("application_submitted", {"ref_number": ref_no})
        return _json_response({"ref_number": ref_no, "status": "submitted"})

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("POST", "/api/step1", handle_step1)
    app.route("POST", "/api/attach", handle_attach)
    app.route("POST", "/api/submit", handle_submit)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create a FakeSiteServer wrapping the ThaiGovSim app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
