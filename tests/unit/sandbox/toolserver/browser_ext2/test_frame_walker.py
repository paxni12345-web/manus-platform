"""Unit tests for browser_ext2.frame_walker."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.frame_walker import (
    find_elements_across_frames,
    walk_frames,
)


def test_finds_form_input_inside_3_level_nested_iframe() -> None:
    root_html = '<div><iframe id="lvl1"></iframe></div>'
    docs = {
        "lvl1": '<div><iframe id="lvl2"></iframe></div>',
        "lvl2": '<div><iframe id="lvl3"></iframe></div>',
        "lvl3": '<form><input id="deep-name" name="customer_name" /></form>',
    }
    tree = walk_frames(root_html, frame_documents=docs)
    matches = find_elements_across_frames(
        tree, tag_name="input", name_attr="customer_name"
    )
    assert len(matches) == 1
    assert matches[0].depth == 3
    assert matches[0].frame_path == ("root", "lvl1", "lvl2", "lvl3")
    assert matches[0].element_id == "deep-name"
