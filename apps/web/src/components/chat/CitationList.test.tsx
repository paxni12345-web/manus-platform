/**
 * Tests for CitationList verifying rendering of CitationRef items and selection callbacks.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CitationList } from "@/components/chat/CitationList";
import type { CitationRef } from "@/lib/citations";

const SAMPLE_CITATIONS: readonly CitationRef[] = [
  {
    id: "c1",
    index: 1,
    title: "Next.js Documentation",
    url: "https://nextjs.org/docs",
    source: "nextjs.org",
    snippet: "App Router reference guide",
  },
  {
    id: "c2",
    index: 2,
    title: "Vitest Guide",
    url: "https://vitest.dev/guide",
  },
];

describe("CitationList", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders numbered CitationRef links with title and snippet", () => {
    const onSelect = vi.fn();
    render(<CitationList citations={SAMPLE_CITATIONS} onSelect={onSelect} />);

    expect(screen.getByText("Sources (2)")).toBeInTheDocument();
    expect(screen.getByText("[1]")).toBeInTheDocument();
    expect(screen.getByText("Next.js Documentation")).toBeInTheDocument();
    expect(screen.getByText("App Router reference guide")).toBeInTheDocument();

    const link = screen.getByRole("link", { name: /Next\.js Documentation/i });
    expect(link).toHaveAttribute("href", "https://nextjs.org/docs");
    fireEvent.click(link);
    expect(onSelect).toHaveBeenCalledWith(SAMPLE_CITATIONS[0]);
  });

  it("renders nothing when citations array is empty", () => {
    const { container } = render(<CitationList citations={[]} />);
    expect(container.firstChild).toBeNull();
  });
});
