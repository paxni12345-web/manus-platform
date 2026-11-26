"use client";

import React from "react";
import Link from "next/link";

export interface MarketplaceListingItem {
  readonly id: string;
  readonly slug: string;
  readonly title: string;
  readonly listingType: "skill" | "connector" | "template" | "agent";
  readonly ownerName: string;
  readonly version: string;
  readonly pricingModel: "free" | "one_time" | "subscription" | "usage";
  readonly priceLabel: string;
  readonly ratingAvg: number;
  readonly installCount: number;
  readonly permissions: readonly string[];
}

export interface ListingCardProps {
  readonly listing: MarketplaceListingItem;
}

/** Catalog card for a marketplace skill, connector, template, or agent. */
export function ListingCard({ listing }: ListingCardProps) {
  return (
    <article className="flex flex-col justify-between rounded-lg border border-border bg-surface p-4 shadow-sm">
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="rounded bg-bg px-2 py-0.5 text-xs font-medium uppercase text-text-muted">
            {listing.listingType}
          </span>
          <span className="text-xs font-semibold text-accent">{listing.priceLabel}</span>
        </div>
        <Link
          href={`/marketplace/${listing.slug}`}
          className="block text-base font-semibold text-text hover:underline"
        >
          {listing.title}
        </Link>
        <p className="text-xs text-text-muted">
          by {listing.ownerName} · v{listing.version}
        </p>
      </div>
      <div className="mt-4 flex items-center justify-between border-t border-border pt-2 text-xs text-text-muted">
        <span>★ {listing.ratingAvg.toFixed(1)}</span>
        <span>{listing.installCount} installs</span>
      </div>
    </article>
  );
}
