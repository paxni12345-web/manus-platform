"""Unit tests for browser_ext2.perception_fusion."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.perception_fusion import fuse_page


def test_stable_element_ids_within_same_step() -> None:
    html = """
    <html><head><title>Shop</title></head>
    <body>
      <button id="buy-btn" aria-label="Checkout">Checkout</button>
      <input id="q" placeholder="Search items" />
    </body></html>
    """
    p1 = fuse_page(
        html,
        url="https://shop.local/cart",
        step_id=3,
        a11y_nodes=[{"id": "buy-btn", "role": "button", "name": "Checkout"}],
        visual_boxes=[{"id": "buy-btn", "x": 10, "y": 20, "width": 100, "height": 36}],
    )
    p2 = fuse_page(
        html,
        url="https://shop.local/cart",
        step_id=3,
        a11y_nodes=[{"id": "buy-btn", "role": "button", "name": "Checkout"}],
        visual_boxes=[{"id": "buy-btn", "x": 10, "y": 20, "width": 100, "height": 36}],
    )
    assert [e.element_id for e in p1.elements] == [e.element_id for e in p2.elements]
    btns = [e for e in p1.elements if e.attrs.get("id") == "buy-btn"]
    assert len(btns) == 1
    assert btns[0].bbox is not None
    assert btns[0].bbox.width == 100.0
    assert btns[0].interactive is True


def test_hidden_elements_marked_invisible() -> None:
    html = '<div><span style="display: none">Secret</span><button>Go</button></div>'
    page = fuse_page(html, step_id=1)
    hidden = [e for e in page.elements if e.text == "Secret"]
    assert hidden and hidden[0].visible is False
