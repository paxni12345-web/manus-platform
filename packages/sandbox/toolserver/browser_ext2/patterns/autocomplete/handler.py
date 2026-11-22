"""Autocomplete pattern handler: type queries and select combobox suggestions."""

from __future__ import annotations

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)


def _selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"#{tag_id.strip()}"
    classes = tag.get("class")
    if isinstance(classes, list) and classes:
        return f"{tag.name}.{'.'.join(str(c) for c in classes[:2] if c)}"
    return tag.name


def _find_input(soup: BeautifulSoup) -> Tag | None:
    for inp in soup.find_all("input"):
        if str(inp.get("role", "")).lower() == "combobox":
            return inp
        if inp.has_attr("aria-autocomplete") or inp.has_attr("list"):
            return inp
    container = soup.select_one(".autocomplete, [data-autocomplete]")
    if container is not None:
        return container.find("input")
    return None


def _find_options(soup: BeautifulSoup) -> list[Tag]:
    options = soup.select('[role="listbox"] [role="option"], .autocomplete-item')
    if options:
        return [o for o in options if str(o.get("aria-disabled", "")).lower() != "true"]
    return list(soup.select("datalist option"))


def _best_option(options: list[Tag], query: str) -> tuple[Tag, str]:
    q = query.strip().lower()
    scored: list[tuple[int, Tag, str]] = []
    for opt in options:
        text = (
            " ".join(opt.get_text(" ", strip=True).split())
            or str(opt.get("value", "")).strip()
        )
        t_low = text.lower()
        if q and t_low == q:
            scored.append((0, opt, text))
        elif q and t_low.startswith(q):
            scored.append((1, opt, text))
        elif q and q in t_low:
            scored.append((2, opt, text))
        else:
            scored.append((3, opt, text))
    scored.sort(key=lambda item: item[0])
    _, best_tag, best_text = scored[0]
    return best_tag, best_text


class AutocompleteHandler:
    """Detect combobox/autocomplete inputs and select matching suggestions."""

    pattern_id: str = "autocomplete"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if an autocomplete/combobox input is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return _find_input(soup) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Select a matching option if rendered, otherwise type the query."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        inp = _find_input(soup)
        if inp is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        query = str(snapshot.metadata.get("query") or inp.get("value") or "").strip()
        options = _find_options(soup)

        if options:
            opt_tag, opt_text = _best_option(options, query)
            action = PatternAction(
                kind="click",
                selector=_selector(opt_tag),
                value=opt_text,
                note="Select matching autocomplete suggestion",
            )
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(action,),
                extracted={
                    "selected_option": opt_text,
                    "option_count": len(options),
                    "query": query,
                },
                attempts=1,
            )

        if not query:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                requires_handoff=True,
                handoff_reason="No autocomplete query or suggestions available.",
                attempts=min(1, max_attempts),
            )

        action = PatternAction(
            kind="type",
            selector=_selector(inp),
            value=query,
            note="Type query into autocomplete input",
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(action,),
            extracted={"query": query, "option_count": 0},
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that input value changed or combobox collapsed after selection."""
        b_inp = _find_input(BeautifulSoup(before.html, "html.parser"))
        a_inp = _find_input(BeautifulSoup(after.html, "html.parser"))
        if b_inp is None or a_inp is None:
            return False
        if str(a_inp.get("value", "")) != str(b_inp.get("value", "")):
            return True
        return (
            str(b_inp.get("aria-expanded", "")).lower() == "true"
            and str(a_inp.get("aria-expanded", "")).lower() == "false"
        )


HANDLER = AutocompleteHandler()

__all__ = ["AutocompleteHandler", "HANDLER"]
