/**
 * Unit tests for DownloadButton covering fresh signed URL reuse, expired URL refresh, and errors.
 *
 * Purpose: Verify DownloadButton avoids redundant fetches when valid and refreshes expired URLs.
 * Constraints: Zero `any`, deterministic clock/mock assertions, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DownloadButton, isSignedUrlExpired } from "./DownloadButton";

describe("DownloadButton", () => {
  afterEach(() => {
    cleanup();
  });

  it("detects missing or expired SignedUrls accurately", () => {
    expect(isSignedUrlExpired(null, 10_000)).toBe(true);
    expect(
      isSignedUrlExpired({ url: "https://cdn.example/f", expires_at: "2020-01-01T00:00:00Z" }),
    ).toBe(true);
    expect(
      isSignedUrlExpired({ url: "https://cdn.example/f", expires_at: "2099-01-01T00:00:00Z" }),
    ).toBe(false);
  });

  it("reuses a non-expired signedUrl without fetching a new one", async () => {
    const fetchSignedUrl = vi.fn();
    const onDownload = vi.fn();

    render(
      <DownloadButton
        fileId="01JFILE01"
        filename="report.md"
        signedUrl={{ url: "https://cdn.example/valid.md", expires_at: "2099-01-01T00:00:00Z" }}
        fetchSignedUrl={fetchSignedUrl}
        onDownload={onDownload}
        locale="en"
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Download file" }));
    await waitFor(() => {
      expect(onDownload).toHaveBeenCalledWith("https://cdn.example/valid.md", "report.md");
    });
    expect(fetchSignedUrl).not.toHaveBeenCalled();
  });

  it("requests a fresh signedUrl when the cached signedUrl is expired", async () => {
    const fetchSignedUrl = vi.fn(async () => ({
      url: "https://cdn.example/refreshed.md",
      expires_at: "2099-01-01T00:00:00Z",
    }));
    const onDownload = vi.fn();

    render(
      <DownloadButton
        fileId="01JFILE01"
        filename="report.md"
        signedUrl={{ url: "https://cdn.example/stale.md", expires_at: "2020-01-01T00:00:00Z" }}
        fetchSignedUrl={fetchSignedUrl}
        onDownload={onDownload}
        locale="th"
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "ดาวน์โหลดไฟล์" }));
    await waitFor(() => {
      expect(fetchSignedUrl).toHaveBeenCalledWith("01JFILE01");
      expect(onDownload).toHaveBeenCalledWith("https://cdn.example/refreshed.md", "report.md");
    });
  });

  it("surfaces accessible error feedback when signed URL fetch fails", async () => {
    const fetchSignedUrl = vi.fn(async () => {
      throw new Error("Signed URL unavailable");
    });

    render(
      <DownloadButton
        fileId="01JFILE01"
        fetchSignedUrl={fetchSignedUrl}
        onDownload={vi.fn()}
        locale="en"
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Download file" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Signed URL unavailable");
  });
});
