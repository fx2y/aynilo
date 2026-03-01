import { NextResponse } from "next/server";
import { LeaderboardResponseSchema, LeaderboardQuerySchema } from "@/lib/schema";
import { upstreamFetch } from "@/lib/api/upstream";
import { upstreamSchemaError, upstreamFetchError, queryParamError } from "@/lib/errors";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<NextResponse> {
  const { searchParams } = new URL(request.url);

  const queryResult = LeaderboardQuerySchema.safeParse(Object.fromEntries(searchParams));
  if (!queryResult.success) return queryParamError(queryResult.error.flatten());
  const { dataset, limit, sort_by } = queryResult.data;

  const qs = new URLSearchParams({ limit: String(limit), sort_by });
  if (dataset) qs.set("dataset", dataset);

  let raw: unknown;
  try {
    raw = await upstreamFetch(`/leaderboard?${qs}`);
  } catch {
    return upstreamFetchError("Failed to fetch leaderboard from upstream");
  }

  const parsed = LeaderboardResponseSchema.safeParse(raw);
  if (!parsed.success) return upstreamSchemaError(parsed.error.flatten());
  return NextResponse.json(parsed.data, {
    headers: { "Cache-Control": "public, s-maxage=60, stale-while-revalidate=300" },
  });
}
