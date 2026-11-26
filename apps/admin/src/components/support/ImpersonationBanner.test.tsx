import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ImpersonationBanner } from "./ImpersonationBanner";

afterEach(cleanup);

describe("ImpersonationBanner", () => {
  it("cannot be dismissed and shows remaining TTL until session ends", () => {
    const onEndSession = vi.fn();
    const { rerender } = render(
      <ImpersonationBanner
        active={true}
        targetUserId="usr_42"
        reason="CASE-123 debugging run"
        remainingSeconds={125}
        onEndSession={onEndSession}
      />,
    );

    expect(screen.getByRole("status")).toHaveTextContent("Remaining TTL: 2m 05s");
    expect(screen.queryByRole("button", { name: /dismiss|close/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "End Session" }));
    expect(onEndSession).toHaveBeenCalledTimes(1);

    rerender(
      <ImpersonationBanner
        active={false}
        targetUserId="usr_42"
        reason="CASE-123 debugging run"
        remainingSeconds={0}
        onEndSession={onEndSession}
      />,
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
