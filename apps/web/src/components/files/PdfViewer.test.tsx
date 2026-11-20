/**
 * Unit tests for PdfViewer verifying lazy iframe mounting via IntersectionObserver and manual open.
 *
 * Purpose: Confirm PDF iframe stays unmounted until scrolled into view or opened, and blocks bad URIs.
 * Constraints: Zero `any`, restores global IntersectionObserver after tests, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PdfViewer } from "./PdfViewer";

describe("PdfViewer", () => {
  const originalObserver = globalThis.IntersectionObserver;

  afterEach(() => {
    cleanup();
    globalThis.IntersectionObserver = originalObserver;
  });

  it("defers mounting PDF iframe until IntersectionObserver detects visibility", () => {
    let observerCallback: IntersectionObserverCallback | null = null;
    const observe = vi.fn();
    const disconnect = vi.fn();

    class MockIntersectionObserver implements IntersectionObserver {
      readonly root = null;
      readonly rootMargin = "0px";
      readonly thresholds = [0];
      constructor(cb: IntersectionObserverCallback) {
        observerCallback = cb;
      }
      observe = observe;
      unobserve = vi.fn();
      disconnect = disconnect;
      takeRecords = () => [];
    }

    globalThis.IntersectionObserver = MockIntersectionObserver;

    render(<PdfViewer url="https://cdn.example/report.pdf" title="Q4 Report" locale="en" />);

    expect(observe).toHaveBeenCalledTimes(1);
    expect(screen.queryByTitle("Q4 Report")).not.toBeInTheDocument();
    expect(screen.getByText("PDF preview deferred until viewed")).toBeInTheDocument();

    act(() => {
      observerCallback?.(
        [{ isIntersecting: true } as IntersectionObserverEntry],
        new MockIntersectionObserver(() => undefined),
      );
    });

    const iframe = screen.getByTitle("Q4 Report");
    expect(iframe).toBeInTheDocument();
    expect(iframe).toHaveAttribute("src", "https://cdn.example/report.pdf");
    expect(iframe).toHaveAttribute("loading", "lazy");
    expect(disconnect).toHaveBeenCalled();
  });

  it("mounts iframe on explicit Open click and blocks unsafe javascript URLs", () => {
    render(<PdfViewer url="javascript:alert(1)" title="Bad PDF" locale="en" />);
    expect(screen.getByText("PDF preview URL unavailable")).toBeInTheDocument();

    cleanup();
    render(<PdfViewer url="/files/doc.pdf" title="Doc PDF" locale="en" />);
    fireEvent.click(screen.getByRole("button", { name: "Open" }));
    expect(screen.getByTitle("Doc PDF")).toHaveAttribute("src", "/files/doc.pdf");
  });
});
