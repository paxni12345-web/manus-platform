"""Long-context compaction/resume scenario test for LC03_spreadsheet_100_edits."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from packages.context.ext2 import (
    BudgetAllocator,
    CacheLayoutPlanner,
    CompactionAuditor,
    CompactionStrategy,
    ContextItem,
    ContextState,
    ExtractiveNotesStrategy,
    FactPinningRegistry,
    HandoffBuilder,
    HierarchicalSummaryStrategy,
    ImageDownscaleStrategy,
    MemoryEntry,
    ProbeQuestion,
    PromptSections,
    ResumePlanner,
    ResumeStep,
    RollingSummaryStrategy,
    SemanticLink,
    TodoRecitation,
    ToolOutputEvictionStrategy,
    WorldStateSnapshot,
    apply_plan,
    diff_world_states,
)
from packages.context.ext2.world_state import FileEntry, UrlEntry

FIXTURE_DIR = (
    Path(__file__).resolve().parents[4]
    / "tests"
    / "fixtures"
    / "long_context"
    / "LC03_spreadsheet_100_edits"
)


def _load_fixture() -> tuple[ContextState, list[ProbeQuestion], int, str]:
    raw_events = [
        json.loads(line)
        for line in (FIXTURE_DIR / "events.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    probe_cfg = yaml.safe_load(
        (FIXTURE_DIR / "probes.yaml").read_text(encoding="utf-8")
    )
    items = [
        ContextItem(
            item_id=e["event_id"],
            role=e["role"],
            content=e["content"],
            tokens=e.get("tokens", 0),
            step=e["step"],
            kind=e["kind"],
            pinned=e.get("pinned", False),
            metadata=e.get("metadata", {}),
        )
        for e in raw_events
    ]
    probes = [ProbeQuestion(**p) for p in probe_cfg["probes"]]
    state = ContextState(
        items=items,
        goal=probe_cfg["description"],
        pinned_facts=[t for p in probes for t in p.expected_terms]
        if probe_cfg["mode"] in {"pinning", "extractive", "rolling", "hierarchical"}
        else [],
    )
    return state, probes, int(probe_cfg["token_budget"]), str(probe_cfg["mode"])


def test_scenario_LC03_spreadsheet_100_edits() -> None:
    """Verify compaction/resume preserves probes within token budget."""
    state, probes, budget, mode = _load_fixture()
    auditor = CompactionAuditor()

    if mode == "rollback":
        unpinned = [i.model_copy(update={"pinned": False}) for i in state.items]
        test_state = state.model_copy(update={"items": unpinned, "pinned_facts": []})
        _, res = auditor.compact_with_audit(
            test_state,
            RollingSummaryStrategy(keep_head=1, keep_tail=2, max_summary_chars=120),
            budget=160,
            probes=probes,
        )
        assert res.rolled_back is True
        assert res.resulting_state == test_state
        return

    if mode == "world_diff":
        ckpt = WorldStateSnapshot(
            checkpoint_id="c1",
            files={
                "config/limits.yaml": FileEntry(
                    path="config/limits.yaml", sha256="a1", size_bytes=10
                )
            },
            urls={
                "https://portal.example.test/rates": UrlEntry(
                    url="https://portal.example.test/rates", content_hash="u1"
                )
            },
        )
        cur = WorldStateSnapshot(
            checkpoint_id="c2",
            files={
                "config/limits.yaml": FileEntry(
                    path="config/limits.yaml", sha256="a2", size_bytes=12
                )
            },
            urls={
                "https://portal.example.test/rates": UrlEntry(
                    url="https://portal.example.test/rates", content_hash="u2"
                )
            },
        )
        diff = diff_world_states(ckpt, cur)
        assert diff.has_changes is True

    if mode == "resume":
        plan = ResumePlanner().plan_resume(
            [
                ResumeStep(step_id="s1", description="done", status="completed"),
                ResumeStep(step_id="s2", description="next", status="pending"),
            ]
        )
        assert plan.already_completed_ids == ["s1"]
        assert plan.next_step_ids == ["s2"]

    if mode == "budget":
        alloc = BudgetAllocator(total_budget=1000).allocate()
        assert alloc["planner"].allocated_tokens < 1000
        assert alloc["verifier"].allocated_tokens > 0

    if mode == "semantic":
        sem = SemanticLink(forbidden_categories={"secrets"})
        sem.add_entry(
            MemoryEntry(
                memory_id="m1", category="prefs", content="allowed_pref_dark_mode"
            )
        )
        sem.add_entry(
            MemoryEntry(memory_id="m2", category="secrets", content="forbidden_secret")
        )
        got = sem.retrieve("dark_mode", allowed_categories={"prefs", "secrets"})
        assert [g.memory_id for g in got] == ["m1"]

    if mode == "cache":
        planner = CacheLayoutPlanner()
        h1 = planner.build(
            PromptSections(
                system_prompt="STATIC_SYSTEM_RULE_V1", volatile_timestamp="t1"
            )
        ).prefix_hash
        h2 = planner.build(
            PromptSections(
                system_prompt="STATIC_SYSTEM_RULE_V1", volatile_timestamp="t2"
            )
        ).prefix_hash
        assert h1 == h2

    if mode == "handoff":
        pkt = HandoffBuilder().build(
            from_agent="a",
            to_agent="b",
            goal=state.goal,
            next_actions=["continue"],
        )
        assert "continue" in pkt.render()

    strategy_map: dict[str, CompactionStrategy] = {
        "hierarchical": HierarchicalSummaryStrategy(chunk_size=10, keep_tail=3),
        "extractive": ExtractiveNotesStrategy(keep_recent=2),
        "rolling": RollingSummaryStrategy(keep_head=1, keep_tail=3),
        "image": ImageDownscaleStrategy(keep_recent_images=1, downscaled_tokens=64),
        "tool_evict": ToolOutputEvictionStrategy(min_evict_tokens=40, keep_recent=1),
    }
    strat = strategy_map.get(mode, RollingSummaryStrategy(keep_head=1, keep_tail=3))
    if mode == "pinning":
        reg = FactPinningRegistry()
        for idx, p in enumerate(probes):
            reg.pin(f"pin-{idx}", p.expected_terms[0])
        state = reg.apply_to_state(state)

    if mode == "todo_recite":
        state = state.model_copy(update={"todos": [probes[0].expected_terms[0]]})
        state = TodoRecitation().recite(state)
        assert probes[0].expected_terms[0] in state.items[-1].content

    c_plan = strat.plan(state, budget=budget)
    compacted = apply_plan(state, c_plan)
    passed_ids, failed_ids = auditor.evaluate(compacted, probes)
    assert not failed_ids, f"Failed probes: {failed_ids}"
    assert len(passed_ids) == len(probes)
