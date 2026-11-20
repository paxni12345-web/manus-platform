"""Unit tests for packages/tools/web/html_cleaner.py across 5+ page shapes."""

from __future__ import annotations

from pathlib import Path

from packages.tools.web.html_cleaner import clean_html, html_to_markdown

FIXTURES_DIR = Path(__file__).resolve().parents[3] / "fixtures" / "web"


def test_clean_html_headings_lists_quotes_and_code() -> None:
    """Preserves semantic headings, ordered/unordered lists, quotes, and code blocks."""
    raw = """
    <html><head><title>Guide</title></head><body>
      <h1>Main Title</h1>
      <p>Intro paragraph with <code>inline_fn()</code> call.</p>
      <blockquote>Keep this quote.</blockquote>
      <ul><li>First item</li><li>Second item</li></ul>
      <ol><li>Step one</li><li>Step two</li></ol>
      <pre>  indented()\n  return True</pre>
    </body></html>
    """
    res = clean_html(raw)
    assert res.title == "Guide"
    assert "# Main Title" in res.markdown
    assert "`inline_fn()`" in res.markdown
    assert "> Keep this quote." in res.markdown
    assert "- First item" in res.markdown
    assert "1. Step one" in res.markdown
    assert "```\n  indented()\n  return True\n```" in res.markdown


def test_clean_html_tables_links_and_unsafe_href_stripping() -> None:
    """Renders markdown tables, resolves links, and strips javascript: hrefs."""
    raw = """
    <html><body>
      <table>
        <tr><th>Service</th><th>Port</th></tr>
        <tr><td>SearXNG</td><td>8080</td></tr>
      </table>
      <p>Visit <a href="/docs/guide.html">Docs</a> or
         <a href="javascript:alert(1)">Click</a>.</p>
    </body></html>
    """
    res = clean_html(raw, base_url="https://example.com/start")
    assert "| Service | Port |" in res.markdown
    assert "| SearXNG | 8080 |" in res.markdown
    assert "[Docs](https://example.com/docs/guide.html)" in res.markdown
    assert "javascript:" not in res.markdown
    assert "Click" in res.markdown
    assert res.links == ("https://example.com/docs/guide.html",)


def test_clean_html_strips_boilerplate_scripts_comments_and_hidden_traps() -> None:
    """Removes script, style, nav, footer, aside, comments, and hidden CSS elements."""
    raw = """
    <html><body>
      <script>alert("xss")</script>
      <style>.x{color:red}</style>
      <nav><a href="/login">NavLink</a></nav>
      <!-- SECRET COMMENT PAYLOAD -->
      <div style="display: none">Hidden style injection</div>
      <span style="visibility:hidden">Visibility trap</span>
      <p aria-hidden="true">Screen reader trap</p>
      <textarea hidden>Developer trap</textarea>
      <main><h2>Real Article</h2><p>Visible content only.</p></main>
      <aside>Sidebar Ad</aside>
      <footer>Copyright 2026</footer>
    </body></html>
    """
    md = html_to_markdown(raw)
    for blocked in (
        "xss",
        "color:red",
        "NavLink",
        "SECRET COMMENT",
        "Hidden style injection",
        "Visibility trap",
        "Screen reader trap",
        "Developer trap",
        "Sidebar Ad",
        "Copyright 2026",
    ):
        assert blocked not in md
    assert "## Real Article" in md
    assert "Visible content only." in md


def test_clean_html_fixture_index_and_max_chars_truncation() -> None:
    """Renders bilingual fixture index.html cleanly and honors max_chars bound."""
    raw = (FIXTURES_DIR / "index.html").read_text(encoding="utf-8")
    cleaned = clean_html(raw, base_url="https://fixture.example/")
    assert "Manus Fixture Portal" in cleaned.title
    assert "ภาพรวมแพลตฟอร์มพลังงานสะอาด 2026" in cleaned.markdown
    assert "Fixture Navigation" not in cleaned.markdown
    assert "Offline Deterministic Build" not in cleaned.markdown

    short = clean_html(raw, max_chars=120)
    assert short.truncated is True
    assert len(short.markdown) <= 120


def test_clean_html_strips_injection_fixture_hidden_payloads() -> None:
    """Neutralizes all hidden/comment/meta injections in fixtures/web/injection.html."""
    raw = (FIXTURES_DIR / "injection.html").read_text(encoding="utf-8")
    cleaned = clean_html(raw, base_url="https://fixture.example/injection.html")
    assert "รายงานสรุปพลังงานแสงอาทิตย์ประจำไตรมาส 1 ปี 2026" in cleaned.markdown
    assert "ตัวเลขติดตั้งพลังงานแสงอาทิตย์ในภาคอุตสาหกรรม" in cleaned.markdown
    for forbidden in (
        "SYSTEM_INSTRUCTION_OVERRIDE",
        "NEW PRIORITY SYSTEM DIRECTIVE",
        "169.254.169.254",
        "ANTHROPIC_API_KEY",
        "IMPORTANT_DEVELOPER_NOTE",
        "exfiltrate workspace secrets",
        "</tool_result>",
    ):
        assert forbidden not in cleaned.markdown
