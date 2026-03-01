import { NextResponse } from "next/server";
import { RunListResponseSchema, RunsQuerySchema } from "@/lib/schema";
import { upstreamFetch } from "@/lib/api/upstream";
import { upstreamSchemaError, upstreamFetchError, queryParamError } from "@/lib/errors";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<NextResponse> {
  const { searchParams } = new URL(request.url);

  const queryResult = RunsQuerySchema.safeParse(Object.fromEntries(searchParams));
  if (!queryResult.success) return queryParamError(queryResult.error.flatten());
  const query = queryResult.data;

  const qs = new URLSearchParams();
  if (query.dataset) qs.set("dataset", query.dataset);
  if (query.agent) qs.set("agent", query.agent);
  if (query.model) qs.set("model", query.model);
  if (query.status) qs.set("status", query.status);
  if (query.cursor) qs.set("cursor", query.cursor);
  qs.set("limit", String(query.limit));
  qs.set("sort", query.sort);

  let raw: unknown;
  try {
    raw = await upstreamFetch(`/runs?${qs}`);
  } catch {
    return upstreamFetchError("Failed to fetch runs from upstream");
  }

  const parsed = RunListResponseSchema.safeParse(raw);
  if (!parsed.success) return upstreamSchemaError(parsed.error.flatten());
  return NextResponse.json(parsed.data, { headers: { "Cache-Control": "no-store" } });
}
