import { describe, expect, it } from "vitest";
import { parseCitations } from "./citations";

describe("parseCitations", () => {
  it("splits text into text and matched citation segments", () => {
    const sources = [
      { id: "c1", index: 1, title: "Docs", url: "https://example.com/docs" },
      { id: "c2", index: 2, title: "API", url: "https://example.com/api" },
    ];
    const res = parseCitations("See [1] and [2] plus [99].", sources);
    expect(res.citations).toHaveLength(2);
    expect(res.segments.filter((s) => s.type === "citation")).toHaveLength(2);
    expect(res.segments[0]).toEqual({ type: "text", value: "See " });
    expect(res.segments[1]?.citation?.title).toBe("Docs");
  });
});
