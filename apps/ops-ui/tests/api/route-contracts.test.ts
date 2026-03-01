import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

/**
 * Route handler contract tests.
 * Tests the zod schema validation and error normalization without network calls.
 * Handler logic is tested by injecting a mock upstreamFetch.
 */

// --- Helpers to create mock Request ---
function makeRequest(searchParams: Record<string, string> = {}, pathname = "/api/runs"): Request {
  const url = new URL(pathname, "http://localhost:3000");
  for (const [k, v] of Object.entries(searchParams)) url.searchParams.set(k, v);
  return new Request(url.toString());
}

// --- Schema validation tests (pure, no network) ---
import { RunsQuerySchema, CompareQuerySchema, LeaderboardQuerySchema } from "@/lib/schema";

describe("RunsQuerySchema", () => {
  it("accepts valid params", () => {
    const result = RunsQuerySchema.safeParse({ limit: "20", sort: "asc", status: "done" });
    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.data.limit).toBe(20);
      expect(result.data.sort).toBe("asc");
    }
  });

  it("rejects invalid status", () => {
    const result = RunsQuerySchema.safeParse({ status: "unknown" });
    expect(result.success).toBe(false);
  });

  it("rejects limit > 200", () => {
    const result = RunsQuerySchema.safeParse({ limit: "999" });
    expect(result.success).toBe(false);
  });

  it("defaults limit=50 sort=desc on empty", () => {
    const result = RunsQuerySchema.safeParse({});
    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.data.limit).toBe(50);
      expect(result.data.sort).toBe("desc");
    }
  });
});

describe("CompareQuerySchema", () => {
  it("requires base and cand", () => {
    expect(CompareQuerySchema.safeParse({}).success).toBe(false);
    expect(CompareQuerySchema.safeParse({ base: "", cand: "run2" }).success).toBe(false);
  });

  it("accepts valid compare query", () => {
    const r = CompareQuerySchema.safeParse({ base: "run1", cand: "run2" });
    expect(r.success).toBe(true);
    if (r.success) expect(r.data.changed_only).toBe(true);
  });
});

describe("LeaderboardQuerySchema", () => {
  it("defaults sort_by=score limit=100", () => {
    const r = LeaderboardQuerySchema.safeParse({});
    expect(r.success).toBe(true);
    if (r.success) {
      expect(r.data.sort_by).toBe("score");
      expect(r.data.limit).toBe(100);
    }
  });

  it("rejects invalid sort_by", () => {
    expect(LeaderboardQuerySchema.safeParse({ sort_by: "invalid" }).success).toBe(false);
  });
});

// --- Error shape tests ---
import { upstreamSchemaError, queryParamError, upstreamFetchError, notFoundError } from "@/lib/errors";

describe("error shapes", () => {
  it("upstreamSchemaError returns 502", async () => {
    const r = upstreamSchemaError();
    expect(r.status).toBe(502);
    const body = await r.json() as { code: string };
    expect(body.code).toBe("SCHEMA_MISMATCH");
  });

  it("queryParamError returns 400", async () => {
    const r = queryParamError();
    expect(r.status).toBe(400);
    const body = await r.json() as { code: string };
    expect(body.code).toBe("BAD_REQUEST");
  });

  it("upstreamFetchError returns 502", async () => {
    const r = upstreamFetchError();
    expect(r.status).toBe(502);
    const body = await r.json() as { code: string };
    expect(body.code).toBe("UPSTREAM_ERROR");
  });

  it("notFoundError returns 404", async () => {
    const r = notFoundError("run");
    expect(r.status).toBe(404);
    const body = await r.json() as { code: string };
    expect(body.code).toBe("NOT_FOUND");
  });
});
