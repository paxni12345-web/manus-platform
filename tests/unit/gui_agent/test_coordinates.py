"""Unit tests for `packages.gui_agent.coordinates`."""

from __future__ import annotations

from packages.gui_agent.coordinates import DisplayGeometry


def test_coordinate_round_trip_within_one_pixel() -> None:
    geo = DisplayGeometry(
        screen_width=1920,
        screen_height=1080,
        model_width=1280,
        model_height=720,
        dpr=2.0,
        monitor_offset_x=1920,
        monitor_offset_y=0,
        letterbox=True,
    )
    for mx, my in [(0, 0), (320, 180), (640, 360), (1279, 719)]:
        sx, sy = geo.model_to_screen(mx, my)
        rx, ry = geo.screen_to_model(sx, sy)
        assert abs(rx - mx) <= 1
        assert abs(ry - my) <= 1


def test_letterbox_padding_round_trip() -> None:
    geo = DisplayGeometry(
        screen_width=1920,
        screen_height=1080,
        model_width=1000,
        model_height=1000,
        letterbox=True,
    )
    sx, sy = geo.model_to_screen(500, 500)
    assert abs(sx - 960) <= 1
    assert abs(sy - 540) <= 1
    rx, ry = geo.screen_to_model(sx, sy)
    assert abs(rx - 500) <= 1
    assert abs(ry - 500) <= 1
