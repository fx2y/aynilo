import type {
  RunListResponse,
  TraceSpec,
  CompareResponse,
  TaskSetListResponse,
  LeaderboardResponse,
} from "@/lib/schema";
import type { RunsQuery, CompareQuery, LeaderboardQuery } from "@/lib/schema";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Shared base URL resolved from NEXT_PUBLIC_* or relative for SSR */
function baseUrl(): string {
  if (typeof window !== "undefined") return "";
  return process.env.NEXT_PUBLIC_BASE_URL ?? "http://localhost:3000";
}

async function fetchJSON<T>(url: string, traceId?: string): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (traceId) headers["x-trace-id"] = traceId;

  const res = await fetch(`${baseUrl()}${url}`, {
    headers,
    cache: "no-store", // Default: no-store per C6.K6 cache correctness
  });

  if (!res.ok) {
    let code = "UNKNOWN";
    try {
      const body = (await res.json()) as { code?: string; error?: string };
      code = body.code ?? code;
    } catch {
      // ignore parse errors
    }
    throw new ApiError(res.status, code, `HTTP ${res.status} from ${url}`);
  }
  return res.json() as Promise<T>;
}

function toQS(params: Record<string, unknown>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") q.set(k, String(v));
  }
  return q.toString();
}

// ── API surface ──────────────────────────────────────────────────────────

export async function fetchRuns(
  query: Partial<RunsQuery> = {},
  opts: { traceId?: string } = {}
): Promise<RunListResponse> {
  return fetchJSON<RunListResponse>(`/api/runs?${toQS(query)}`, opts.traceId);
}

export async function fetchRun(
  id: string,
  opts: { traceId?: string } = {}
): Promise<TraceSpec> {
  return fetchJSON<TraceSpec>(`/api/runs/${encodeURIComponent(id)}`, opts.traceId);
}

export async function fetchTrace(
  id: string,
  opts: { traceId?: string } = {}
): Promise<TraceSpec> {
  return fetchJSON<TraceSpec>(`/api/traces/${encodeURIComponent(id)}`, opts.traceId);
}

export async function fetchCompare(
  query: CompareQuery,
  opts: { traceId?: string } = {}
): Promise<CompareResponse> {
  return fetchJSON<CompareResponse>(`/api/compare?${toQS(query)}`, opts.traceId);
}

export async function fetchTasksets(
  params: { cursor?: string; limit?: number } = {},
  opts: { traceId?: string } = {}
): Promise<TaskSetListResponse> {
  return fetchJSON<TaskSetListResponse>(`/api/tasksets?${toQS(params)}`, opts.traceId);
}

export async function fetchLeaderboard(
  query: Partial<LeaderboardQuery> = {},
  opts: { traceId?: string } = {}
): Promise<LeaderboardResponse> {
  return fetchJSON<LeaderboardResponse>(`/api/leaderboard?${toQS(query)}`, opts.traceId);
}

/** Single API client export for component use */
export const api = {
  runs: fetchRuns,
  run: fetchRun,
  trace: fetchTrace,
  compare: fetchCompare,
  tasksets: fetchTasksets,
  leaderboard: fetchLeaderboard,
} as const;
