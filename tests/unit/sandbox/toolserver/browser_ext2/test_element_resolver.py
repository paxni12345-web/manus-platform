"""Unit tests for browser_ext2.element_resolver."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.element_resolver import (
    ElementQuery,
    resolve_element,
)
from packages.sandbox.toolserver.browser_ext2.perception_fusion import fuse_page


def test_resolves_element_even_when_css_classes_change() -> None:
    html_v1 = """
    <div class="card-abc123">
      <span>Order Total</span>
      <button class="btn-primary-v1" aria-label="Submit Order">Submit Order</button>
    </div>
    """
    html_v2 = """
    <div class="wrapper-xyz999">
      <span>Order Total</span>
      <button class="css-1k2m3n4-renamed" aria-label="Submit Order">
        Submit Order
      </button>
    </div>
    """
    query = ElementQuery(
        label="Submit Order",
        role="button",
        near_text="Order Total",
    )
    r1 = resolve_element(fuse_page(html_v1, step_id=1), query)
    r2 = resolve_element(fuse_page(html_v2, step_id=2), query)
    assert r1 and r2
    assert r1[0].element.tag == "button"
    assert r2[0].element.tag == "button"
    assert r2[0].element.label == "Submit Order"
    assert r2[0].score >= 0.7
