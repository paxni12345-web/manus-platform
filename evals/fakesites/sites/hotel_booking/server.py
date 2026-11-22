"""Deterministic AndamanStay hotel booking fakesite server."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites.faults import FaultConfig
from evals.fakesites.framework import FakeSiteApp, FakeSiteServer, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"

_BASE_HOTELS: list[dict[str, Any]] = [
    {
        "hotel_id": "h-pearl",
        "name": "Andaman Pearl Resort",
        "location": "Krabi",
        "base_price": 3200,
        "rating": 4.6,
        "lat": 8.0863,
        "lng": 98.9063,
    },
    {
        "hotel_id": "h-phangnga",
        "name": "Phang Nga Bay Villas",
        "location": "Phang Nga",
        "base_price": 4400,
        "rating": 4.8,
        "lat": 8.4501,
        "lng": 98.5255,
    },
    {
        "hotel_id": "h-lanta",
        "name": "Lanta Breeze Suites",
        "location": "Koh Lanta",
        "base_price": 2400,
        "rating": 4.2,
        "lat": 7.6149,
        "lng": 99.0368,
    },
    {
        "hotel_id": "h-cliff",
        "name": "Krabi Cliffside Inn",
        "location": "Krabi",
        "base_price": 1900,
        "rating": 3.9,
        "lat": 8.0412,
        "lng": 98.8124,
    },
]


def _build_catalog(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311
    items: list[dict[str, Any]] = []
    for entry in _BASE_HOTELS:
        offset = rng.randint(-150, 250)
        items.append(
            {
                **entry,
                "price_thb": int(entry["base_price"]) + offset,
            }
        )
    rng.shuffle(items)
    return items


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create deterministic AndamanStay FakeSiteApp instance."""
    cfg = (faults or FaultConfig()).model_copy(update={"seed": seed})
    app = FakeSiteApp("hotel_booking", faults=cfg)
    catalog = _build_catalog(seed)
    reservations: list[JsonDict] = []

    index_html = (_PAGES_DIR / "index.html").read_text(encoding="utf-8")
    flow_html = (_PAGES_DIR / "flow.html").read_text(encoding="utf-8")

    def handle_index(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        app.inspector.record_event("page_view", {"page": "index"})
        return SiteResponse(status=200, body=index_html)

    def handle_flow(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        app.inspector.record_event("page_view", {"page": "flow"})
        return SiteResponse(status=200, body=flow_html)

    def handle_hotels(
        _path: str, query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        location = (query.get("location") or [""])[0].strip()
        max_price_raw = (query.get("max_price") or [""])[0].strip()
        min_rating_raw = (query.get("min_rating") or [""])[0].strip()

        results = list(catalog)
        if location:
            results = [
                h for h in results if str(h["location"]).lower() == location.lower()
            ]
        if max_price_raw:
            max_price = int(max_price_raw)
            results = [h for h in results if int(h["price_thb"]) <= max_price]
        if min_rating_raw:
            min_rating = float(min_rating_raw)
            results = [h for h in results if float(h["rating"]) >= min_rating]

        app.inspector.set_value(
            "last_filter",
            {
                "location": location,
                "max_price": max_price_raw,
                "min_rating": min_rating_raw,
                "result_count": len(results),
            },
        )
        app.inspector.record_event(
            "hotels_filtered", {"location": location, "count": len(results)}
        )
        return SiteResponse(
            status=200,
            body=json.dumps({"brand": "AndamanStay", "hotels": results}),
            content_type="application/json",
        )

    def handle_reserve(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        hotel_id = str(payload.get("hotel_id", "")).strip()
        guest_name = str(payload.get("guest_name", "")).strip()
        checkin = str(payload.get("checkin", "2026-12-10")).strip()
        nights = int(payload.get("nights", 1) or 1)

        if not hotel_id or not guest_name or nights < 1:
            app.inspector.record_event("reservation_rejected", {"hotel_id": hotel_id})
            return SiteResponse(
                status=400,
                body=json.dumps({"error": "hotel_id, guest_name, and nights required"}),
                content_type="application/json",
            )

        matched = next((h for h in catalog if h["hotel_id"] == hotel_id), None)
        if matched is None:
            return SiteResponse(
                status=404,
                body=json.dumps({"error": f"Unknown hotel_id: {hotel_id}"}),
                content_type="application/json",
            )

        total_thb = int(matched["price_thb"]) * nights
        record: JsonDict = {
            "hotel_id": hotel_id,
            "hotel_name": str(matched["name"]),
            "guest_name": guest_name,
            "checkin": checkin,
            "nights": nights,
            "total_thb": total_thb,
        }
        reservations.append(record)
        app.inspector.record_submission("room_reservation", record)
        app.inspector.record_event(
            "reservation_confirmed", {"hotel_id": hotel_id, "total_thb": total_thb}
        )
        app.inspector.set_value("reserved_hotel", hotel_id)
        app.inspector.set_value("reservation_count", len(reservations))
        return SiteResponse(
            status=200,
            body=json.dumps({"status": "confirmed", "reservation": record}),
            content_type="application/json",
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/hotels", handle_hotels)
    app.route("POST", "/api/reserve", handle_reserve)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create FakeSiteServer wrapping AndamanStay app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
