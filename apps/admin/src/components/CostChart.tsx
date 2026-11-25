"use client";

import { useMemo, useState } from "react";
import { Badge, Button, Table } from "@agent/ui";
import type { AdminCostPoint } from "../lib/admin-api";
import { formatNumber, formatUsd } from "../lib/format";

export interface CostChartProps {
  data: AdminCostPoint[];
  title?: string;
}

export function CostChart({ data, title = "Cost Breakdown" }: CostChartProps) {
  const [showTable, setShowTable] = useState(false);

  const { totalCost, maxCost } = useMemo(() => {
    let total = 0;
    let max = 0;
    for (const point of data) {
      const val = Number(point.cost_usd) || 0;
      total += val;
      if (val > max) max = val;
    }
    return { totalCost: total, maxCost: max || 1 };
  }, [data]);

  return (
    <div className="space-y-4 rounded-lg border border-border bg-surface-elevated p-4 shadow-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-text">{title}</h3>
          <p className="text-xs text-text-muted">
            Total: <span className="font-semibold text-text" data-testid="cost-total">{formatUsd(totalCost)}</span>
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => setShowTable((prev) => !prev)}
        >
          {showTable ? "Show chart" : "Show fallback table"}
        </Button>
      </div>

      {showTable ? (
        <Table
          data={data.map((d, i) => ({ ...d, id: `${d.date}-${d.model}-${i}` }))}
          caption="Cost breakdown table"
          columns={[
            { key: "date", header: "Date", accessor: (r) => r.date },
            { key: "model", header: "Model", accessor: (r) => r.model },
            {
              key: "tokens",
              header: "Tokens (In / Out)",
              align: "right",
              accessor: (r) => `${formatNumber(r.tokens_in)} / ${formatNumber(r.tokens_out)}`,
            },
            {
              key: "cost",
              header: "Cost",
              align: "right",
              accessor: (r) => formatUsd(r.cost_usd),
            },
          ]}
        />
      ) : (
        <div className="space-y-2" role="region" aria-label="Cost bar chart">
          {data.map((point, index) => {
            const val = Number(point.cost_usd) || 0;
            const pct = Math.max(2, Math.round((val / maxCost) * 100));
            return (
              <div key={`${point.date}-${point.model}-${index}`} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-text">
                    {point.date} · {point.model}
                    {point.anomaly ? (
                      <Badge variant="danger" size="sm" className="ml-2">
                        Anomaly
                      </Badge>
                    ) : null}
                  </span>
                  <span className="tabular-nums text-text-muted">{formatUsd(val)}</span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface">
                  <div
                    className={`h-full rounded-full ${point.anomaly ? "bg-danger" : "bg-primary"}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
