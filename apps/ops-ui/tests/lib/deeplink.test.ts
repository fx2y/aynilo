import { describe, it, expect } from "vitest";
import { runLink, traceLink, compareLink } from "@/lib/deeplink";

describe("runLink", () => {
  it("produces /runs/<id>", () => {
    expect(runLink("abc-123")).toBe("/runs/abc-123");
  });

  it("encodes special chars", () => {
    expect(runLink("run/with space")).toBe("/runs/run%2Fwith%20space");
  });
});

describe("traceLink", () => {
  it("produces /traces/<id> without step", () => {
    expect(traceLink("trace-1")).toBe("/traces/trace-1");
  });

  it("appends ?step=N when step provided", () => {
    expect(traceLink("trace-1", 42)).toBe("/traces/trace-1?step=42");
  });

  it("step=0 is included (not falsy-skipped)", () => {
    expect(traceLink("trace-1", 0)).toBe("/traces/trace-1?step=0");
  });
});

describe("compareLink", () => {
  it("produces /compare?base=a&cand=b", () => {
    const url = compareLink("run-a", "run-b");
    const parsed = new URL(url, "http://localhost");
    expect(parsed.pathname).toBe("/compare");
    expect(parsed.searchParams.get("base")).toBe("run-a");
    expect(parsed.searchParams.get("cand")).toBe("run-b");
  });

  it("same inputs always produce same output (deterministic)", () => {
    expect(compareLink("x", "y")).toBe(compareLink("x", "y"));
  });
});
