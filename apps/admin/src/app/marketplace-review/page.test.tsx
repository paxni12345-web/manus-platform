import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import MarketplaceReviewPage, { type SubmissionQueueItem } from "./page";

afterEach(cleanup);

describe("MarketplaceReviewPage", () => {
  it("hides submissions created by the current reviewer", () => {
    const items: SubmissionQueueItem[] = [
      {
        id: "sub-own",
        listingTitle: "My Own Skill",
        submitterId: "staff-1",
        version: "1.0.0",
        status: "pending_review",
      },
      {
        id: "sub-other",
        listingTitle: "External Skill",
        submitterId: "creator-2",
        version: "1.1.0",
        status: "pending_review",
      },
    ];

    render(<MarketplaceReviewPage currentReviewerId="staff-1" initialItems={items} />);
    expect(screen.queryByText(/My Own Skill/)).not.toBeInTheDocument();
    expect(screen.getByText(/External Skill/)).toBeInTheDocument();
  });
});
