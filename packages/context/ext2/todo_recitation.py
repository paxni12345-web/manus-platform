"""Todo recitation: anchors goal and active todos at the tail of context."""

from __future__ import annotations

from packages.context.ext2.strategies.base import (
    ContextItem,
    ContextState,
    estimate_tokens,
)

RECITATION_ITEM_ID = "todo-recitation-tail"


class TodoRecitation:
    """Appends/updates a goal + todo recitation block at the very end of context."""

    def format_block(self, goal: str, todos: list[str]) -> str:
        """Render deterministic recitation text."""
        lines = ["[ACTIVE GOAL & TODO RECITATION]"]
        if goal.strip():
            lines.append(f"Goal: {goal.strip()}")
        if todos:
            lines.append("Pending Todos:")
            for idx, todo in enumerate(todos, start=1):
                lines.append(f"{idx}. {todo}")
        return "\n".join(lines)

    def recite(self, state: ContextState) -> ContextState:
        """Remove any stale recitation block and place fresh one at the tail."""
        filtered = [i for i in state.items if i.item_id != RECITATION_ITEM_ID]
        if not state.goal.strip() and not state.todos:
            return state.model_copy(update={"items": filtered})

        text = self.format_block(state.goal, state.todos)
        last_step = max((i.step for i in filtered), default=0)
        recitation_item = ContextItem(
            item_id=RECITATION_ITEM_ID,
            role="system",
            content=text,
            tokens=estimate_tokens(text),
            step=last_step,
            kind="recitation",
            pinned=True,
        )
        filtered.append(recitation_item)
        return state.model_copy(update={"items": filtered})
