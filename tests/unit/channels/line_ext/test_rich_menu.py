"""Unit tests for packages.channels.line_ext.rich_menu."""

from __future__ import annotations

from packages.channels.line_ext.rich_menu import RichMenuArea, RichMenuManager


def test_rich_menu_update_reflects_for_bound_user() -> None:
    mgr = RichMenuManager()
    area_v1 = RichMenuArea(0, 0, 1250, 843, "postback", "menu:v1", label="หน้าหลัก")
    mgr.upsert_menu("menu-1", "Main Menu", "เมนู", [area_v1])
    mgr.bind_user("U123", "menu-1")

    area_v2 = RichMenuArea(0, 0, 1250, 843, "postback", "menu:v2", label="เมนูใหม่")
    mgr.upsert_menu("menu-1", "Main Menu v2", "เมนูใหม่", [area_v2])

    active = mgr.get_active_menu("U123")
    assert active is not None
    assert active.name == "Main Menu v2"
    assert active.areas[0].data == "menu:v2"
