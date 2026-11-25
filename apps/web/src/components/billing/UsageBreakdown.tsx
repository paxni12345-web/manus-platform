/**
 * Credit usage breakdown by category (LLM model, sandbox, tool) with SVG bar chart + fallback table.
 *
 * Purpose: Visualize credit consumption across meter kinds and verify exact total sum.
 * Constraints: Zero `any`, accessible chart + table, <= 150 LOC.
 */

"use client";

import { clsx } from "clsx";
import { BarChart3 } from "lucide-react";

export interface UsageBreakdownItem {
  readonly kind: "llm" | "sandbox" | "tool";
  readonly label: string;
  readonly credits: number;
}

export interface UsageBreakdownProps {
  readonly items: readonly UsageBreakdownItem[];
  readonly className?: string;
}

const KIND_LABELS: Readonly<Record<UsageBreakdownItem["kind"], string>> = {
  llm: "LLM",
  sandbox: "Sandbox",
  tool: "Tools",
};

/** Accessible SVG bar chart and fallback table for model/sandbox/tool credit usage. */
export function UsageBreakdown({ items, className }: UsageBreakdownProps) {
  const total = items.reduce((sum, item) => sum + item.credits, 0);
  const maxVal = Math.max(...items.map((item) => item.credits), 1);

  return (
    <figure
      aria-label="Credit Usage Breakdown"
      className={clsx("space-y-4 rounded-xl border border-border bg-surface p-5", className)}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-4 w-4 text-primary" aria-hidden="true" />
          <figcaption className="text-sm font-semibold text-text">
            Usage by Model, Sandbox &amp; Tool
          </figcaption>
        </div>
        <span data-testid="usage-breakdown-total" className="font-mono text-sm font-bold text-text">
          {total.toFixed(2)} credits
        </span>
      </div>

      {items.length > 0 && (
        <svg
          role="img"
          aria-label={`Total credit usage: ${total.toFixed(2)}`}
          viewBox={`0 0 ${Math.max(280, items.length * 80)} 110`}
          className="h-28 w-full"
        >
          {items.map((item, idx) => {
            const slot = Math.max(280, items.length * 80) / items.length;
            const barW = Math.min(40, slot - 16);
            const x = idx * slot + (slot - barW) / 2;
            const h = item.credits > 0 ? Math.max(4, (item.credits / maxVal) * 72) : 2;
            const y = 80 - h;
            return (
              <g key={`${item.kind}-${item.label}`}>
                <title>{`${item.label}: ${item.credits.toFixed(2)} credits`}</title>
                <rect x={x} y={y} width={barW} height={h} rx={4} className="fill-primary" />
                <text
                  x={x + barW / 2}
                  y={100}
                  textAnchor="middle"
                  className="fill-current text-[10px] text-text-muted"
                >
                  {item.label.slice(0, 10)}
                </text>
              </g>
            );
          })}
        </svg>
      )}

      <table className="w-full border-collapse text-left text-xs">
        <thead>
          <tr className="border-b border-border text-text-muted">
            <th scope="col" className="py-1.5 pr-3 font-medium">
              Category
            </th>
            <th scope="col" className="py-1.5 pr-3 font-medium">
              Resource
            </th>
            <th scope="col" className="py-1.5 text-right font-medium">
              Credits
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={`${item.kind}-${item.label}`} className="border-b border-border/60 last:border-b-0">
              <td className="py-1.5 pr-3 text-text-muted">{KIND_LABELS[item.kind]}</td>
              <td className="py-1.5 pr-3 font-medium text-text">{item.label}</td>
              <td className="py-1.5 text-right font-mono text-text">{item.credits.toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
