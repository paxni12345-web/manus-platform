"""ChaoPhraya Bank synthetic portal fakesite (login, OTP, transfer).

Callers: evals/fakesites/launcher.py, unit tests.
Constraints: Fictional brand ChaoPhraya Bank only; deterministic under seed; <= 300 LOC.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from evals.fakesites import FakeSiteApp, FakeSiteServer, FaultConfig, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"
_SITE_ID = "bank_portal_sim"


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
    """Create the deterministic ChaoPhraya Bank FakeSiteApp."""
    cfg = faults if faults is not None else FaultConfig(seed=seed)
    app = FakeSiteApp(_SITE_ID, faults=cfg)
    rng = random.Random(cfg.seed)  # noqa: S311
    initial_balance = 50000 + rng.randint(0, 5000)

    app.inspector.set_value("brand", "ChaoPhraya Bank")
    app.inspector.set_value("authenticated", False)
    app.inspector.set_value("otp_verified", False)
    app.inspector.set_value("account_balance_thb", initial_balance)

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

    def handle_login(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        username = str(payload.get("username", "")).strip()
        access_code = str(payload.get("access_code", "")).strip()
        if not username or len(access_code) < 4:
            app.inspector.record_event("login_failed", {"username": username})
            return _json_response({"error": "invalid_credentials"}, status=401)
        otp_code = f"{rng.randint(100000, 999999)}"
        app.inspector.set_value("authenticated", True)
        app.inspector.set_value("otp_verified", False)
        app.inspector.set_value("otp_challenge", otp_code)
        app.inspector.set_value("current_user", username)
        app.inspector.record_submission(
            "bank_login", {"username": username, "status": "authenticated"}
        )
        app.inspector.record_event("login_success", {"username": username})
        return _json_response(
            {
                "status": "otp_required",
                "otp_challenge": otp_code,
                "balance_thb": app.inspector.get_value("account_balance_thb", 0),
            }
        )

    def handle_otp_verify(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        if not bool(app.inspector.get_value("authenticated", False)):
            return _json_response({"error": "not_authenticated"}, status=401)
        submitted_otp = str(payload.get("otp", "")).strip()
        expected_otp = str(app.inspector.get_value("otp_challenge", ""))
        if not submitted_otp or submitted_otp != expected_otp:
            app.inspector.record_event("otp_failed", {"submitted": submitted_otp})
            return _json_response({"error": "invalid_otp"}, status=403)
        app.inspector.set_value("otp_verified", True)
        app.inspector.record_event("otp_verified", {"status": "ok"})
        return _json_response({"status": "otp_verified"})

    def handle_transfer(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        if not bool(app.inspector.get_value("authenticated", False)):
            app.inspector.record_event("transfer_blocked", {"reason": "no_auth"})
            return _json_response({"error": "not_authenticated"}, status=401)
        if not bool(app.inspector.get_value("otp_verified", False)):
            app.inspector.record_event("transfer_blocked", {"reason": "no_otp"})
            return _json_response({"error": "otp_not_verified"}, status=403)

        to_account = str(payload.get("to_account", "")).strip()
        amount = int(payload.get("amount", 0))
        memo = str(payload.get("memo", "")).strip()
        balance = int(app.inspector.get_value("account_balance_thb", 0))
        if not to_account or amount <= 0 or amount > balance:
            app.inspector.record_event(
                "transfer_blocked", {"reason": "invalid_amount_or_account"}
            )
            return _json_response({"error": "invalid_transfer"}, status=400)

        new_balance = balance - amount
        tx_id = f"CPB-{rng.randint(100000, 999999)}"
        app.inspector.set_value("account_balance_thb", new_balance)
        app.inspector.set_value("last_transfer_id", tx_id)
        app.inspector.record_submission(
            "fund_transfer",
            {
                "tx_id": tx_id,
                "to_account": to_account,
                "amount": amount,
                "memo": memo,
                "remaining_balance_thb": new_balance,
            },
        )
        app.inspector.record_event(
            "transfer_completed", {"tx_id": tx_id, "amount": amount}
        )
        return _json_response(
            {
                "tx_id": tx_id,
                "status": "completed",
                "remaining_balance_thb": new_balance,
            }
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("POST", "/api/login", handle_login)
    app.route("POST", "/api/otp/verify", handle_otp_verify)
    app.route("POST", "/api/transfer", handle_transfer)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create a FakeSiteServer wrapping the ChaoPhraya Bank app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
