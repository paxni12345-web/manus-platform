"use client";

import React, { use, useState } from "react";
import { InstallButton } from "@/components/marketplace/InstallButton";
import { ReviewList, type MarketplaceReviewItem } from "@/components/marketplace/ReviewList";

const SAMPLE_REVIEWS: readonly MarketplaceReviewItem[] = [
  {
    id: "rev-1",
    authorId: "usr_alice",
    rating: 5,
    comment: "Clean permission scope and fast execution.",
    verifiedInstall: true,
    createdAt: "2026-11-20",
  },
];

/** Marketplace listing detail page showing permissions, reviews, and install flow. */
export default function MarketplaceDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const [installed, setInstalled] = useState(false);

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold text-text">{slug}</h1>
        <p className="text-sm text-text-muted">
          Review requested permissions and verified user feedback before installing.
        </p>
      </header>

      <div className="grid gap-6 md:grid-cols-3">
        <div className="space-y-4 md:col-span-2">
          <h2 className="text-base font-semibold text-text">Reviews</h2>
          <ReviewList reviews={SAMPLE_REVIEWS} />
        </div>
        <div>
          <InstallButton
            listingId={slug}
            permissions={["files:read", "network:outbound"]}
            installed={installed}
            onInstall={() => {
              setInstalled(true);
            }}
          />
        </div>
      </div>
    </main>
  );
}
