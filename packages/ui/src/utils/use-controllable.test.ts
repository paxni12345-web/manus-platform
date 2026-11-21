import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { useControllable } from "./use-controllable";

describe("useControllable", () => {
  it("manages internal state when uncontrolled", () => {
    const onChange = vi.fn();
    const { result } = renderHook(() =>
      useControllable({ defaultValue: "a", onChange }),
    );
    expect(result.current[0]).toBe("a");
    act(() => {
      result.current[1]("b");
    });
    expect(result.current[0]).toBe("b");
    expect(onChange).toHaveBeenCalledWith("b");
  });

  it("delegates state updates to onChange when controlled", () => {
    const onChange = vi.fn();
    const { result, rerender } = renderHook(
      ({ val }: { val: string }) =>
        useControllable({ value: val, defaultValue: "a", onChange }),
      { initialProps: { val: "a" } },
    );
    expect(result.current[0]).toBe("a");
    act(() => {
      result.current[1]("b");
    });
    expect(onChange).toHaveBeenCalledWith("b");
    expect(result.current[0]).toBe("a");
    rerender({ val: "b" });
    expect(result.current[0]).toBe("b");
  });
});
