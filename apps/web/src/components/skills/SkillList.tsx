/**
 * Filterable grid of SkillCard items with scope tabs and search input.
 *
 * Purpose: Let users browse builtin, personal, and organization skills.
 */

"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import type { SkillItem, SkillScope } from "@/hooks/use-skills";

import { SkillCard } from "./SkillCard";

export interface SkillListProps {
  readonly skills: readonly SkillItem[];
  readonly onInstall?: (skill: SkillItem) => void;
  readonly onUninstall?: (skill: SkillItem) => void;
  readonly onToggle?: (skill: SkillItem) => void;
  readonly busy?: boolean;
}

type ScopeFilter = "all" | SkillScope;

/** Tabbed and searchable skill catalog list. */
export function SkillList({
  skills,
  onInstall,
  onUninstall,
  onToggle,
  busy = false,
}: SkillListProps) {
  const [scope, setScope] = useState<ScopeFilter>("all");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return skills.filter((skill) => {
      if (scope !== "all" && skill.scope !== scope) return false;
      if (!q) return true;
      return (
        skill.name.toLowerCase().includes(q) || skill.description.toLowerCase().includes(q)
      );
    });
  }, [skills, scope, query]);

  const renderGrid = () =>
    filtered.length === 0 ? (
      <div className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-text-muted">
        No skills found.
      </div>
    ) : (
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {filtered.map((skill) => (
          <SkillCard
            key={skill.id}
            skill={skill}
            onInstall={onInstall}
            onUninstall={onUninstall}
            onToggle={onToggle}
            busy={busy}
          />
        ))}
      </div>
    );

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs value={scope} onValueChange={(v) => setScope(v as ScopeFilter)}>
          <TabsList aria-label="Filter skills by scope">
            <TabsTrigger value="all">All</TabsTrigger>
            <TabsTrigger value="builtin">Built-in</TabsTrigger>
            <TabsTrigger value="mine">Mine</TabsTrigger>
            <TabsTrigger value="org">Org</TabsTrigger>
          </TabsList>
          <TabsContent value={scope} className="hidden">
            {null}
          </TabsContent>
        </Tabs>

        <div className="relative w-full sm:max-w-xs">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search skills..."
            aria-label="Search skills"
            className="h-9 w-full rounded-md border border-border bg-surface pl-9 pr-3 text-sm text-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          />
        </div>
      </div>

      {renderGrid()}
    </div>
  );
}
