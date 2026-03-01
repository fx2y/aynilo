import { describe, it, expect, vi, beforeEach } from "vitest";

/**
 * Route handler contract tests.
 * Tests the zod schema validation and error normalization without network calls.
 * Handler logic is tested by injecting a mock upstreamFetch.
 */

// ── Mock upstreamFetch before any handler imports ──────────────────────────
vi.mock("@/lib/api/upstream", () => ({ upstreamFetch: vi.fn() }));
// Mock config so handlers can be imported without real env vars
vi.mock("@/lib/config", () => ({
  getCfg: () => ({ RUNS_API: "http://upstream:8080", RUNS_API_TOKEN: "test-token" }),
}));

import { upstreamFetch } from "@/lib/api/upstream";
import { ApiError } from "@/lib/api/client";

const mockFetch = vi.mocked(upstreamFetch);

// Route handlers
import { GET as runsGET } from "@/app/api/runs/route";
import { GET as tasksetsGET } from "@/app/api/tasksets/route";
import { GET as compareGET } from "@/app/api/compare/route";
import { GET as leaderboardGET } from "@/app/api/leaderboard/route";
import { GET as runsIdGET } from "@/app/api/runs/[id]/route";
import { GET as tracesIdGET } from "@/app/api/traces/[id]/route";

// --- Helpers ---
function req(sp: Record<string, string> = {}, path = "/api/runs"): Request {
  const url = new URL(path, "http://localhost:3000");
  for (const [k, v] of Object.entries(sp)) url.searchParams.set(k, v);
  return new Request(url.toString());
}

function idParams(id: string) {
  return { params: Promise.resolve({ id }) };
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

// ── Handler fault matrix ───────────────────────────────────────────────────

describe("GET /api/runs – fault matrix", () => {
  beforeEach(() => mockFetch.mockReset());

  it("200 with valid upstream response", async () => {
    mockFetch.mockResolvedValueOnce({ items: [], next_cursor: null });
    const res = await runsGET(req());
    expect(res.status).toBe(200);
    const body = await res.json() as { items: unknown[] };
    expect(Array.isArray(body.items)).toBe(true);
  });

  it("502 on upstream schema mismatch", async () => {
    mockFetch.mockResolvedValueOnce({ totally: "wrong" });
    const res = await runsGET(req());
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("SCHEMA_MISMATCH");
  });

  it("502 on network failure", async () => {
    mockFetch.mockRejectedValueOnce(new Error("ECONNREFUSED"));
    const res = await runsGET(req());
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("UPSTREAM_ERROR");
  });

  it("400 on invalid query params", async () => {
    const res = await runsGET(req({ limit: "99999" }));
    expect(res.status).toBe(400);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("BAD_REQUEST");
  });
});

describe("GET /api/tasksets – fault matrix", () => {
  beforeEach(() => mockFetch.mockReset());

  it("200 with valid upstream response", async () => {
    mockFetch.mockResolvedValueOnce({ items: [], next_cursor: null });
    const res = await tasksetsGET(req({}, "/api/tasksets"));
    expect(res.status).toBe(200);
  });

  it("502 on schema mismatch", async () => {
    mockFetch.mockResolvedValueOnce({ bad: true });
    const res = await tasksetsGET(req({}, "/api/tasksets"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("SCHEMA_MISMATCH");
  });

  it("502 on network failure", async () => {
    mockFetch.mockRejectedValueOnce(new Error("timeout"));
    const res = await tasksetsGET(req({}, "/api/tasksets"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("UPSTREAM_ERROR");
  });
});

describe("GET /api/compare – fault matrix", () => {
  beforeEach(() => mockFetch.mockReset());

  it("400 when base/cand missing", async () => {
    const res = await compareGET(req({}, "/api/compare"));
    expect(res.status).toBe(400);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("BAD_REQUEST");
  });

  it("200 with valid upstream response", async () => {
    mockFetch.mockResolvedValueOnce({
      base_run_id: "a", cand_run_id: "b",
      delta_score: 0.1, tasks: [], summary: {},
    });
    const res = await compareGET(req({ base: "a", cand: "b" }, "/api/compare"));
    expect(res.status).toBe(200);
  });

  it("502 on schema mismatch", async () => {
    mockFetch.mockResolvedValueOnce({ wrong: true });
    const res = await compareGET(req({ base: "a", cand: "b" }, "/api/compare"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("SCHEMA_MISMATCH");
  });

  it("502 on network failure", async () => {
    mockFetch.mockRejectedValueOnce(new Error("ECONNREFUSED"));
    const res = await compareGET(req({ base: "a", cand: "b" }, "/api/compare"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("UPSTREAM_ERROR");
  });
});

describe("GET /api/leaderboard – fault matrix", () => {
  beforeEach(() => mockFetch.mockReset());

  it("200 with valid upstream", async () => {
    mockFetch.mockResolvedValueOnce({ items: [] });
    const res = await leaderboardGET(req({}, "/api/leaderboard"));
    expect(res.status).toBe(200);
  });

  it("400 on invalid sort_by", async () => {
    const res = await leaderboardGET(req({ sort_by: "invalid" }, "/api/leaderboard"));
    expect(res.status).toBe(400);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("BAD_REQUEST");
  });

  it("502 on schema mismatch", async () => {
    mockFetch.mockResolvedValueOnce({ bad: "shape" });
    const res = await leaderboardGET(req({}, "/api/leaderboard"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("SCHEMA_MISMATCH");
  });

  it("502 on network failure", async () => {
    mockFetch.mockRejectedValueOnce(new Error("timeout"));
    const res = await leaderboardGET(req({}, "/api/leaderboard"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("UPSTREAM_ERROR");
  });
});

describe("GET /api/runs/[id] – fault matrix", () => {
  beforeEach(() => mockFetch.mockReset());

  const validTrace = {
    trace_id: "trace-1", run_id: "run-1",
    schema_version: "0.1", steps: [], artifacts: {}, cost: {}, meta: {},
  };

  it("200 with valid trace", async () => {
    mockFetch.mockResolvedValueOnce(validTrace);
    const res = await runsIdGET(req({}, "/api/runs/run-1"), idParams("run-1"));
    expect(res.status).toBe(200);
  });

  it("404 on ApiError 404 from upstream", async () => {
    mockFetch.mockRejectedValueOnce(new ApiError(404, "NOT_FOUND", "not found"));
    const res = await runsIdGET(req({}, "/api/runs/missing"), idParams("missing"));
    expect(res.status).toBe(404);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("NOT_FOUND");
  });

  it("502 on schema mismatch", async () => {
    mockFetch.mockResolvedValueOnce({ bad: true });
    const res = await runsIdGET(req({}, "/api/runs/run-1"), idParams("run-1"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("SCHEMA_MISMATCH");
  });

  it("502 on network failure", async () => {
    mockFetch.mockRejectedValueOnce(new Error("ECONNREFUSED"));
    const res = await runsIdGET(req({}, "/api/runs/run-1"), idParams("run-1"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("UPSTREAM_ERROR");
  });
});

describe("GET /api/traces/[id] – fault matrix", () => {
  beforeEach(() => mockFetch.mockReset());

  const validTrace = {
    trace_id: "trace-1", run_id: "run-1",
    schema_version: "0.1", steps: [], artifacts: {}, cost: {}, meta: {},
  };

  it("200 with valid trace", async () => {
    mockFetch.mockResolvedValueOnce(validTrace);
    const res = await tracesIdGET(req({}, "/api/traces/trace-1"), idParams("trace-1"));
    expect(res.status).toBe(200);
  });

  it("404 on ApiError 404 from upstream", async () => {
    mockFetch.mockRejectedValueOnce(new ApiError(404, "NOT_FOUND", "not found"));
    const res = await tracesIdGET(req({}, "/api/traces/missing"), idParams("missing"));
    expect(res.status).toBe(404);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("NOT_FOUND");
  });

  it("502 on schema mismatch", async () => {
    mockFetch.mockResolvedValueOnce({ bad: true });
    const res = await tracesIdGET(req({}, "/api/traces/trace-1"), idParams("trace-1"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("SCHEMA_MISMATCH");
  });

  it("502 on network failure", async () => {
    mockFetch.mockRejectedValueOnce(new Error("ECONNREFUSED"));
    const res = await tracesIdGET(req({}, "/api/traces/trace-1"), idParams("trace-1"));
    expect(res.status).toBe(502);
    const body = await res.json() as { code: string };
    expect(body.code).toBe("UPSTREAM_ERROR");
  });
});
