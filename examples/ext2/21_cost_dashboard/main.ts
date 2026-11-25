/**
 * Runnable example: aggregate usage API entries into a team cost summary.
 */

export interface UsageRecord {
  readonly teamId: string;
  readonly model: string;
  readonly inputTokens: number;
  readonly outputTokens: number;
  readonly costUsd: number;
}

export interface TeamCostSummary {
  readonly teamId: string;
  readonly totalCostUsd: number;
  readonly totalCostThb: number;
  readonly totalTokens: number;
}

const USD_TO_THB = 35.0;

export function summarizeTeamCosts(
  records: readonly UsageRecord[],
): TeamCostSummary[] {
  const byTeam = new Map<string, { costUsd: number; tokens: number }>();
  for (const row of records) {
    const prev = byTeam.get(row.teamId) ?? { costUsd: 0, tokens: 0 };
    byTeam.set(row.teamId, {
      costUsd: prev.costUsd + row.costUsd,
      tokens: prev.tokens + row.inputTokens + row.outputTokens,
    });
  }
  return Array.from(byTeam.entries()).map(([teamId, agg]) => ({
    teamId,
    totalCostUsd: Number(agg.costUsd.toFixed(4)),
    totalCostThb: Number((agg.costUsd * USD_TO_THB).toFixed(2)),
    totalTokens: agg.tokens,
  }));
}

const sample: UsageRecord[] = [
  { teamId: "growth", model: "gpt-4o-mini", inputTokens: 1200, outputTokens: 400, costUsd: 0.0042 },
  { teamId: "growth", model: "claude-sonnet", inputTokens: 3000, outputTokens: 900, costUsd: 0.0225 },
  { teamId: "finance", model: "gpt-4o-mini", inputTokens: 800, outputTokens: 200, costUsd: 0.0021 },
];

console.log(JSON.stringify(summarizeTeamCosts(sample), null, 2));
