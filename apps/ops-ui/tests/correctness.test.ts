/**
 * Correctness / property tests (C6.W6.T3).
 * Covers: cursor monotonicity, compare-cache determinism, undefined-leak guards,
 * repro-cmd invariants, and deeplink null-safety.
 *
 * All checks are pure (no I/O); run in < 100ms.
 */
import { describe, it, expect } from "vitest";
import { encodeCursor, decodeCursor, buildCursorPage } from "@/lib/pagination";
import { compareCacheKey, COMPARE_REVALIDATE_S } from "@/lib/cache";
import { reproCmd } from "@/lib/repro";
import { runLink, traceLink, compareLink } from "@/lib/deeplink";

// ── Cursor monotonicity (property) ───────────────────────────────────────

describe("cursor: monotonicity property", () => {
  it("successive pages always have strictly greater offsets", () => {
    const limit = 20;
    let prevOffset = -1;
    for (let page = 0; page < 10; page++) {
      const curOffset = page * limit;
      const items = Array.from({ length: limit }, (_, i) => i + curOffset);
      const result = buildCursorPage(items, limit, curOffset);
      if (result.next_cursor) {
        const decoded = decodeCursor(result.next_cursor);
        const nextOffset = decoded.offset as number;
        expect(nextOffset).toBeGreaterThan(prevOffset);
        prevOffset = nextOffset;
      }
    }
  });

  it("cursor is always a valid base64url string (no +, /, =)", () => {
    for (const offset of [0, 1, 50, 999, 99999]) {
      const cursor = encodeCursor({ offset });
      expect(cursor).toMatch(/^[A-Za-z0-9_-]+$/);
    }
  });

  it("encode → decode → encode is identity", () => {
    const payloads = [
      { offset: 0 },
      { offset: 100, dataset: "gsm8k" },
      { offset: 42, sort: "asc", status: "done" },
    ];
    for (const p of payloads) {
      expect(encodeCursor(decodeCursor(encodeCursor(p)))).toBe(encodeCursor(p));
    }
  });

  it("last page (fewer items than limit) yields null next_cursor", () => {
    const items = [1, 2, 3];
    const page = buildCursorPage(items, 50, 0);
    expect(page.next_cursor).toBeNull();
  });

  it("full page (items === limit) always yields non-null next_cursor", () => {
    for (const limit of [1, 10, 50, 200]) {
      const items = Array.from({ length: limit }, (_, i) => i);
      const page = buildCursorPage(items, limit, 0);
      expect(page.next_cursor).not.toBeNull();
    }
  });
});

// ── Compare-cache determinism ─────────────────────────────────────────────

describe("compareCacheKey: determinism", () => {
  it("commutative: key(a,b) === key(b,a)", () => {
    expect(compareCacheKey("run-alpha", "run-beta")).toBe(
      compareCacheKey("run-beta", "run-alpha")
    );
  });

  it("idempotent: calling twice returns same string", () => {
    const k1 = compareCacheKey("x", "y");
    const k2 = compareCacheKey("x", "y");
    expect(k1).toBe(k2);
  });

  it("different pairs produce different keys", () => {
    expect(compareCacheKey("a", "b")).not.toBe(compareCacheKey("a", "c"));
    expect(compareCacheKey("a", "b")).not.toBe(compareCacheKey("d", "b"));
  });

  it("changed_only=true vs false produces different keys", () => {
    expect(compareCacheKey("a", "b", true)).not.toBe(compareCacheKey("a", "b", false));
  });

  it("key starts with 'compare:' prefix", () => {
    expect(compareCacheKey("x", "y")).toMatch(/^compare:/);
  });

  it("COMPARE_REVALIDATE_S is a positive integer", () => {
    expect(Number.isInteger(COMPARE_REVALIDATE_S)).toBe(true);
    expect(COMPARE_REVALIDATE_S).toBeGreaterThan(0);
  });
});

// ── Undefined-leak guards ─────────────────────────────────────────────────

describe("undefined-leak: no function returns undefined or null unexpectedly", () => {
  it("encodeCursor never returns undefined", () => {
    const cases = [{}, { offset: 0 }, { a: "b", c: 1 }];
    for (const c of cases) {
      const result = encodeCursor(c);
      expect(result).toBeDefined();
      expect(result).not.toBeNull();
      expect(typeof result).toBe("string");
    }
  });

  it("decodeCursor never returns null for valid cursors", () => {
    const cursor = encodeCursor({ offset: 42 });
    const result = decodeCursor(cursor);
    expect(result).not.toBeNull();
    expect(typeof result).toBe("object");
  });

  it("buildCursorPage items array is always defined", () => {
    const page = buildCursorPage([], 50, 0);
    expect(Array.isArray(page.items)).toBe(true);
  });

  it("compareCacheKey never returns empty string", () => {
    expect(compareCacheKey("a", "b").length).toBeGreaterThan(0);
    expect(compareCacheKey("", "").length).toBeGreaterThan(0);
  });

  it("runLink never returns empty string", () => {
    const ids = ["abc", "run-001", "has space", "has/slash"];
    for (const id of ids) {
      expect(runLink(id).length).toBeGreaterThan(0);
      expect(runLink(id)).not.toBeNull();
    }
  });

  it("traceLink never returns empty string", () => {
    expect(traceLink("t1").length).toBeGreaterThan(0);
    expect(traceLink("t1", 0).length).toBeGreaterThan(0);
    expect(traceLink("t1", 100).length).toBeGreaterThan(0);
  });

  it("compareLink never returns empty string", () => {
    expect(compareLink("a", "b").length).toBeGreaterThan(0);
  });
});

// ── Repro command invariants ──────────────────────────────────────────────

describe("reproCmd: property invariants", () => {
  it("always returns a non-empty string", () => {
    const ids = ["abc", "trace-001", "sha256:deadbeef"];
    for (const id of ids) {
      const cmd = reproCmd(id);
      expect(typeof cmd).toBe("string");
      expect(cmd.length).toBeGreaterThan(0);
    }
  });

  it("always contains the trace id verbatim", () => {
    const traceId = "trace-abc123";
    expect(reproCmd(traceId)).toContain(traceId);
  });

  it("always contains '--local' flag", () => {
    expect(reproCmd("any-id")).toContain("--local");
  });

  it("never contains 'undefined' literal", () => {
    expect(reproCmd("t1")).not.toContain("undefined");
    expect(reproCmd("t1")).not.toContain("null");
  });

  it("is deterministic: same id → same cmd", () => {
    expect(reproCmd("t1")).toBe(reproCmd("t1"));
  });
});

// ── Deeplink null-safety ──────────────────────────────────────────────────

describe("deeplink: null-safety and structural properties", () => {
  it("runLink always starts with /runs/", () => {
    expect(runLink("abc")).toMatch(/^\/runs\//);
    expect(runLink("")).toMatch(/^\/runs\//);
  });

  it("traceLink always starts with /traces/", () => {
    expect(traceLink("t1")).toMatch(/^\/traces\//);
    expect(traceLink("t1", 5)).toMatch(/^\/traces\//);
  });

  it("compareLink always contains /compare", () => {
    expect(compareLink("a", "b")).toContain("/compare");
  });

  it("compareLink contains both base and cand params", () => {
    const url = new URL(compareLink("run-a", "run-b"), "http://localhost");
    expect(url.searchParams.get("base")).toBe("run-a");
    expect(url.searchParams.get("cand")).toBe("run-b");
  });

  it("traceLink step=0 is NOT omitted (falsy guard)", () => {
    const link = traceLink("t1", 0);
    expect(link).toContain("step=0");
  });

  it("traceLink without step has no query string", () => {
    expect(traceLink("t1")).not.toContain("?");
  });
});
