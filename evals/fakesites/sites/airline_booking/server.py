"""GarudaAirSim synthetic airline booking fakesite (search, passenger, seat/book).

Callers: evals/fakesites/launcher.py, unit tests.
Constraints: Fictional brand GarudaAirSim only; deterministic under seed; <= 300 LOC.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites import FakeSiteApp, FakeSiteServer, FaultConfig, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"
_SITE_ID = "airline_booking"


def _load_page(filename: str) -> str:
    return (_PAGES_DIR / filename).read_text(encoding="utf-8")


def _json_response(payload: JsonDict, status: int = 200) -> SiteResponse:
    return SiteResponse(
        status=status,
        body=json.dumps(payload, ensure_ascii=False),
        content_type="application/json; charset=utf-8",
    )


def _build_flights(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311
    return [
        {
            "flight_id": "GA-101",
            "origin": "BKK",
            "destination": "CNX",
            "depart": "08:30",
            "fare_thb": 1650 + rng.randint(0, 300),
            "taken_seats": ["1A", "2B"],
        },
        {
            "flight_id": "GA-205",
            "origin": "BKK",
            "destination": "HKT",
            "depart": "13:15",
            "fare_thb": 1950 + rng.randint(0, 350),
            "taken_seats": ["1C", "3A"],
        },
        {
            "flight_id": "GA-312",
            "origin": "BKK",
            "destination": "KBV",
            "depart": "17:45",
            "fare_thb": 1790 + rng.randint(0, 250),
            "taken_seats": ["4D"],
        },
    ]


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create the deterministic GarudaAirSim FakeSiteApp."""
    cfg = faults if faults is not None else FaultConfig(seed=seed)
    app = FakeSiteApp(_SITE_ID, faults=cfg)
    rng = random.Random(cfg.seed)  # noqa: S311
    flights = _build_flights(cfg.seed)

    app.inspector.set_value("brand", "GarudaAirSim")
    app.inspector.set_value("booking_status", "idle")
    app.inspector.set_value("selected_flight", None)
    app.inspector.set_value("passenger", None)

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

    def handle_flights(
        _path: str, query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        origin = (query.get("origin", [""])[0]).strip().upper()
        dest = (query.get("destination", [""])[0]).strip().upper()
        matches = [
            f
            for f in flights
            if (not origin or f["origin"] == origin)
            and (not dest or f["destination"] == dest)
        ]
        app.inspector.record_event(
            "flight_search",
            {"origin": origin, "destination": dest, "count": len(matches)},
        )
        return _json_response({"brand": "GarudaAirSim", "flights": matches})

    def handle_passenger(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        flight_id = str(payload.get("flight_id", "")).strip().upper()
        full_name = str(payload.get("full_name", "")).strip()
        passport_no = str(payload.get("passport_no", "")).strip()
        flight = next((f for f in flights if f["flight_id"] == flight_id), None)
        if flight is None or not full_name or not passport_no:
            return _json_response({"error": "invalid_passenger_or_flight"}, status=400)
        pax: JsonDict = {
            "flight_id": flight_id,
            "full_name": full_name,
            "passport_no": passport_no,
        }
        app.inspector.set_value("selected_flight", flight_id)
        app.inspector.set_value("passenger", pax)
        app.inspector.record_submission("passenger_info", pax)
        app.inspector.record_event("passenger_saved", {"flight_id": flight_id})
        return _json_response({"status": "passenger_saved", "flight_id": flight_id})

    def handle_book(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        flight_id = str(app.inspector.get_value("selected_flight", "") or "")
        pax = app.inspector.get_value("passenger", None)
        seat_no = str(payload.get("seat_no", "")).strip().upper()
        baggage_kg = int(payload.get("baggage_kg", 0))
        flight = next((f for f in flights if f["flight_id"] == flight_id), None)
        if flight is None or pax is None or not seat_no:
            return _json_response({"error": "missing_booking_prereqs"}, status=400)
        if seat_no in flight["taken_seats"]:
            app.inspector.record_event(
                "seat_conflict", {"flight_id": flight_id, "seat_no": seat_no}
            )
            return _json_response({"error": "seat_already_taken"}, status=409)
        pnr = f"GAS{rng.randint(10000, 99999)}"
        total_thb = int(flight["fare_thb"]) + (max(0, baggage_kg - 15) * 40)
        app.inspector.set_value("seat_no", seat_no)
        app.inspector.set_value("booking_pnr", pnr)
        app.inspector.set_value("booking_status", "confirmed")
        app.inspector.record_submission(
            "flight_booking",
            {
                "pnr": pnr,
                "flight_id": flight_id,
                "seat_no": seat_no,
                "baggage_kg": baggage_kg,
                "total_thb": total_thb,
            },
        )
        app.inspector.record_event(
            "booking_confirmed", {"pnr": pnr, "seat_no": seat_no}
        )
        return _json_response(
            {
                "pnr": pnr,
                "flight_id": flight_id,
                "seat_no": seat_no,
                "total_thb": total_thb,
                "status": "confirmed",
            }
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/flights", handle_flights)
    app.route("POST", "/api/passenger", handle_passenger)
    app.route("POST", "/api/book", handle_book)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create a FakeSiteServer wrapping the GarudaAirSim app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
