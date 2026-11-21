import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { SearchInput } from "./SearchInput";

describe("SearchInput", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("debounces onDebouncedChange by debounceMs", () => {
    vi.useFakeTimers();
    const onChange = vi.fn();
    const onDebouncedChange = vi.fn();

    render(
      <SearchInput
        label="Search"
        debounceMs={250}
        onChange={onChange}
        onDebouncedChange={onDebouncedChange}
      />,
    );

    const input = screen.getByRole("searchbox", { name: "Search" });
    fireEvent.change(input, { target: { value: "h" } });
    fireEvent.change(input, { target: { value: "he" } });
    fireEvent.change(input, { target: { value: "hello" } });

    expect(onChange).toHaveBeenCalledTimes(3);
    expect(onDebouncedChange).not.toHaveBeenCalled();

    act(() => {
      vi.advanceTimersByTime(249);
    });
    expect(onDebouncedChange).not.toHaveBeenCalled();

    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(onDebouncedChange).toHaveBeenCalledTimes(1);
    expect(onDebouncedChange).toHaveBeenCalledWith("hello");
  });

  it("clears value immediately when clear button is clicked", () => {
    vi.useFakeTimers();
    const onDebouncedChange = vi.fn();
    const onClear = vi.fn();

    render(
      <SearchInput
        label="Search"
        defaultValue="initial"
        onDebouncedChange={onDebouncedChange}
        onClear={onClear}
      />,
    );

    const clearBtn = screen.getByRole("button", { name: "Clear search" });
    fireEvent.click(clearBtn);

    expect(screen.getByRole("searchbox")).toHaveValue("");
    expect(onDebouncedChange).toHaveBeenCalledWith("");
    expect(onClear).toHaveBeenCalledTimes(1);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<SearchInput label="ค้นหา" defaultValue="ข้อความ" />);
    await expectNoA11yViolations(container);
  });
});
