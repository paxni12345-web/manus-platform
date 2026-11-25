import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { RtlProvider, useRtl } from "./RtlProvider";

function DirectionProbe() {
  const { locale, dir, isRtl } = useRtl();
  return (
    <span data-testid="probe">
      {locale}:{dir}:{String(isRtl)}
    </span>
  );
}

describe("RtlProvider", () => {
  afterEach(() => {
    cleanup();
    document.documentElement.dir = "ltr";
    document.documentElement.lang = "th";
  });

  it("updates dir immediately on container and documentElement when switching to ar", () => {
    const { container, rerender } = render(
      <RtlProvider locale="th">
        <DirectionProbe />
      </RtlProvider>,
    );

    expect(screen.getByTestId("probe").textContent).toBe("th:ltr:false");
    expect(container.firstElementChild?.getAttribute("dir")).toBe("ltr");
    expect(document.documentElement.dir).toBe("ltr");

    rerender(
      <RtlProvider locale="ar">
        <DirectionProbe />
      </RtlProvider>,
    );

    expect(screen.getByTestId("probe").textContent).toBe("ar:rtl:true");
    expect(container.firstElementChild?.getAttribute("dir")).toBe("rtl");
    expect(document.documentElement.dir).toBe("rtl");

    rerender(
      <RtlProvider locale="en">
        <DirectionProbe />
      </RtlProvider>,
    );

    expect(screen.getByTestId("probe").textContent).toBe("en:ltr:false");
    expect(container.firstElementChild?.getAttribute("dir")).toBe("ltr");
  });
});
