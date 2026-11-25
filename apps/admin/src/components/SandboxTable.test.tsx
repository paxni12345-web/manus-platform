import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SandboxTable } from "./SandboxTable";

describe("SandboxTable", () => {
  it("requires confirmation dialog before calling onTerminate", () => {
    const onTerminate = vi.fn();
    render(
      <SandboxTable
        sandboxes={[
          {
            id: "sbx_orphan_1",
            task_id: null,
            pool: "default-linux",
            status: "orphan",
            cpu_cores: 2,
            memory_mb: 2048,
            started_at: "2026-11-25T08:00:00Z",
          },
        ]}
        onTerminate={onTerminate}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Terminate" }));
    expect(onTerminate).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Confirm Terminate" }));
    expect(onTerminate).toHaveBeenCalledWith("sbx_orphan_1");
  });
});
