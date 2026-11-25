# Estimate Cost Before Running a Task

Use the pre-flight cost estimator to preview expected token and tool spend before launching a task.

## Steps

1. Call `POST /api/v1/usage/estimate` with `mode` (`fast` or `deep`), `prompt`, and `expected_steps`.
2. Review the returned `estimated_usd` and `estimated_thb` range.
3. Adjust `max_budget_usd` or switch to `mode: fast` if the estimate exceeds your team budget.
