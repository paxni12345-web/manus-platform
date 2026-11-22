# Wide Research (Map-Reduce) Guidelines

When executing `wide_research` across many items (companies, papers, products, URLs):

1. **Split cleanly**: Partition the target list into independent, self-contained units. Respect token and USD budgets per child (`shard_items`, `split_budget`), reserving ~15% for final aggregation.
2. **Enforce output schema**: Every subagent MUST return structured findings with:
   - `topic`: concise entity/item name
   - `summary`: factual finding
   - `key_value`: primary metric or attribute (if applicable)
   - `source_url`: verifiable URL or workspace file path
3. **Bound concurrency**: Never exceed the configured `max_concurrency` semaphore. Report progress via `WideResearchProgress` at throttled intervals.
4. **Reduce & deduplicate**: Merge child outputs using `aggregate_findings`, collapsing duplicates and preserving source attribution on every row. Clearly report any failed items rather than silently dropping them.
