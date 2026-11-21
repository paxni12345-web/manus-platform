import { describe, expect, it } from "vitest";
import { cn } from "./cn";

describe("cn utility", () => {
  it("merges conditional classes and resolves Tailwind conflicts", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
    expect(cn("bg-primary", false && "bg-danger", "text-sm")).toBe("bg-primary text-sm");
    expect(cn("text-text", undefined, null, "text-danger")).toBe("text-danger");
  });
});
