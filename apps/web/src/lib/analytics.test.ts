import { afterEach, describe, expect, it, vi } from "vitest";
import { configureAnalytics, resetAnalytics, trackEvent } from "./analytics";

describe("analytics", () => {
  afterEach(() => {
    resetAnalytics();
  });

  it("does not emit events when consent is not granted", () => {
    const transport = vi.fn();
    configureAnalytics({ consentGranted: false, transport });
    const sent = trackEvent("page_view", { page: "/connectors" });
    expect(sent).toBe(false);
    expect(transport).not.toHaveBeenCalled();
  });

  it("emits sanitized events when opt-in consent is granted", () => {
    const transport = vi.fn();
    configureAnalytics({ consentGranted: true, transport });
    const sent = trackEvent("connector_clicked", {
      provider: "github",
      email: "user@example.com",
      token: "secret",
    });
    expect(sent).toBe(true);
    expect(transport).toHaveBeenCalledTimes(1);
    const payload = transport.mock.calls[0]?.[0];
    expect(payload.event).toBe("connector_clicked");
    expect(payload.properties).toEqual({ provider: "github" });
  });
});
