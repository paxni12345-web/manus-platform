"use client";

import React, { useMemo, useState } from "react";
import { ListingCard, type MarketplaceListingItem } from "@/components/marketplace/ListingCard";

const SAMPLE_LISTINGS: readonly MarketplaceListingItem[] = [
  {
    id: "lst-1",
    slug: "sql-analyzer",
    title: "SQL Query Analyzer",
    listingType: "skill",
    ownerName: "DataLabs",
    version: "1.2.0",
    pricingModel: "free",
    priceLabel: "Free",
    ratingAvg: 4.8,
    installCount: 420,
    permissions: ["db:read"],
  },
  {
    id: "lst-2",
    slug: "thai-tax-connector",
    title: "Thai e-Tax Connector",
    listingType: "connector",
    ownerName: "FinBridge",
    version: "2.0.1",
    pricingModel: "subscription",
    priceLabel: "$19/mo",
    ratingAvg: 4.9,
    installCount: 185,
    permissions: ["network:outbound", "secrets:read"],
  },
];

/** Public marketplace catalog page with category filter and search. */
export default function MarketplacePage() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<string>("all");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return SAMPLE_LISTINGS.filter((item) => {
      if (category !== "all" && item.listingType !== category) return false;
      if (q && !item.title.toLowerCase().includes(q) && !item.slug.includes(q)) return false;
      return true;
    });
  }, [query, category]);

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold text-text">Marketplace</h1>
        <p className="text-sm text-text-muted">
          Discover verified skills, connectors, templates, and agents.
        </p>
      </header>

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search marketplace..."
          className="flex-1 rounded border border-border bg-bg px-3 py-2 text-sm text-text"
        />
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          aria-label="Filter by category"
          className="rounded border border-border bg-bg px-3 py-2 text-sm text-text"
        >
          <option value="all">All Categories</option>
          <option value="skill">Skills</option>
          <option value="connector">Connectors</option>
          <option value="template">Templates</option>
          <option value="agent">Agents</option>
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {filtered.map((item) => (
          <ListingCard key={item.id} listing={item} />
        ))}
      </div>
    </main>
  );
}
