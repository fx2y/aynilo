import { NextResponse } from "next/server";
import { CompareResponseSchema, CompareQuerySchema } from "@/lib/schema";
import { upstreamFetch } from "@/lib/api/upstream";
import { upstreamSchemaError, upstreamFetchError, queryParamError } from "@/lib/errors";
import { COMPARE_REVALIDATE_S } from "@/lib/cache";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<NextResponse> {
  const { searchParams } = new URL(request.url);

  const queryResult = CompareQuerySchema.safeParse(Object.fromEntries(searchParams));
  if (!queryResult.success) return queryParamError(queryResult.error.flatten());
  const { base, cand, changed_only } = queryResult.data;

  const qs = new URLSearchParams({ base, cand, changed_only: String(changed_only) });

  let raw: unknown;
  try {
    raw = await upstreamFetch(`/compare?${qs}`);
  } catch {
    return upstreamFetchError("Failed to fetch compare from upstream");
  }

  const parsed = CompareResponseSchema.safeParse(raw);
  if (!parsed.success) return upstreamSchemaError(parsed.error.flatten());
  return NextResponse.json(parsed.data, {
    headers: { "Cache-Control": `s-maxage=${COMPARE_REVALIDATE_S}, stale-while-revalidate=10` },
  });
}
