import { describe, it, expect } from "vitest";
import { encodeCursor, decodeCursor, buildCursorPage, parseFilter } from "@/lib/pagination";

describe("encodeCursor / decodeCursor", () => {
  it("round-trips arbitrary payload", () => {
    const payload = { offset: 100, dataset: "gsm8k", ts: "2024-01-01" };
    expect(decodeCursor(encodeCursor(payload))).toEqual(payload);
  });

  it("encodes to base64url (no + or /)", () => {
    const cursor = encodeCursor({ offset: 0 });
    expect(cursor).toMatch(/^[A-Za-z0-9_-]+$/);
  });

  it("is idempotent: encode(decode(encode(x))) === encode(x)", () => {
    const payload = { offset: 50 };
    const c1 = encodeCursor(payload);
    const c2 = encodeCursor(decodeCursor(c1));
    expect(c1).toBe(c2);
  });

  it("throws on malformed cursor", () => {
    expect(() => decodeCursor("not-valid-base64url!!!")).toThrow();
  });
});

describe("buildCursorPage", () => {
  it("returns null next_cursor on last page (fewer items than limit)", () => {
    const page = buildCursorPage([1, 2, 3], 10, 0);
    expect(page.next_cursor).toBeNull();
    expect(page.items).toHaveLength(3);
  });

  it("returns next_cursor when items === limit", () => {
    const items = Array.from({ length: 50 }, (_, i) => i);
    const page = buildCursorPage(items, 50, 0);
    expect(page.next_cursor).not.toBeNull();
    // Monotonic: cursor encodes offset 50
    const decoded = decodeCursor(page.next_cursor!);
    expect(decoded.offset).toBe(50);
  });

  it("monotonic progression: each next_cursor offset > previous", () => {
    const items = Array.from({ length: 20 }, (_, i) => i);
    const p1 = buildCursorPage(items, 20, 0);
    const p2 = buildCursorPage(items, 20, 20);
    const off1 = decodeCursor(p1.next_cursor!).offset as number;
    const off2 = decodeCursor(p2.next_cursor!).offset as number;
    expect(off2).toBeGreaterThan(off1);
  });
});

describe("parseFilter", () => {
  function sp(obj: Record<string, string>) {
    return new URLSearchParams(obj);
  }

  it("returns defaults for empty params", () => {
    const f = parseFilter(sp({}));
    expect(f.limit).toBe(50);
    expect(f.sort).toBe("desc");
    expect(f.status).toBeUndefined();
  });

  it("clamps limit to [1, 200]", () => {
    expect(parseFilter(sp({ limit: "9999" })).limit).toBe(200);
    expect(parseFilter(sp({ limit: "0" })).limit).toBe(1);
  });

  it("rejects invalid status", () => {
    expect(parseFilter(sp({ status: "hacked" })).status).toBeUndefined();
  });

  it("accepts valid status", () => {
    expect(parseFilter(sp({ status: "done" })).status).toBe("done");
  });
});
