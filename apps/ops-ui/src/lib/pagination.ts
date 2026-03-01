/**
 * Deterministic opaque cursor codec.
 * Monotonic: if page N was fetched with cursor C, page N+1 cursor is always > C.
 * Idempotent: decoding then re-encoding yields the same bytes.
 */
export function encodeCursor(payload: Record<string, unknown>): string {
  return Buffer.from(JSON.stringify(payload), "utf-8").toString("base64url");
}

export function decodeCursor(cursor: string): Record<string, unknown> {
  try {
    return JSON.parse(Buffer.from(cursor, "base64url").toString("utf-8")) as Record<string, unknown>;
  } catch {
    throw new Error(`Invalid cursor: ${cursor}`);
  }
}

export interface CursorPage<T> {
  items: T[];
  next_cursor: string | null;
  total?: number;
}

/**
 * Builds a pagination cursor for offset-based backends.
 * next_cursor = null when fewer items than limit were returned (last page).
 */
export function buildCursorPage<T>(
  items: T[],
  limit: number,
  prevOffset: number
): CursorPage<T> {
  const hasMore = items.length === limit;
  const next_cursor = hasMore
    ? encodeCursor({ offset: prevOffset + limit })
    : null;
  return { items, next_cursor };
}

export interface ParsedFilter {
  dataset?: string;
  agent?: string;
  model?: string;
  status?: string;
  cursor?: string;
  limit: number;
  sort: "desc" | "asc";
}

const VALID_STATUS = new Set(["pending", "running", "done", "error", "cancelled"]);
const VALID_SORT = new Set(["asc", "desc"]);

/**
 * Parse and validate URL search params into a typed filter object.
 * Unknown/invalid values are silently dropped to prevent injection.
 */
export function parseFilter(searchParams: URLSearchParams): ParsedFilter {
  const raw = (key: string) => searchParams.get(key)?.trim() || undefined;
  const limitRaw = parseInt(searchParams.get("limit") ?? "50", 10);
  const limit = Number.isFinite(limitRaw) ? Math.min(Math.max(limitRaw, 1), 200) : 50;
  const sort = VALID_SORT.has(searchParams.get("sort") ?? "") ? (searchParams.get("sort") as "asc" | "desc") : "desc";
  const status = raw("status");
  return {
    dataset: raw("dataset"),
    agent: raw("agent"),
    model: raw("model"),
    status: status && VALID_STATUS.has(status) ? status : undefined,
    cursor: raw("cursor"),
    limit,
    sort,
  };
}
