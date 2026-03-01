import { NextResponse } from "next/server";
import { TaskSetListResponseSchema } from "@/lib/schema";
import { upstreamFetch } from "@/lib/api/upstream";
import { upstreamSchemaError, upstreamFetchError } from "@/lib/errors";
import { parseFilter } from "@/lib/pagination";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<NextResponse> {
  const { searchParams } = new URL(request.url);
  const filter = parseFilter(searchParams);

  const qs = new URLSearchParams();
  if (filter.cursor) qs.set("cursor", filter.cursor);
  qs.set("limit", String(filter.limit));

  let raw: unknown;
  try {
    raw = await upstreamFetch(`/tasksets?${qs}`);
  } catch {
    return upstreamFetchError("Failed to fetch tasksets from upstream");
  }

  const parsed = TaskSetListResponseSchema.safeParse(raw);
  if (!parsed.success) return upstreamSchemaError(parsed.error.flatten());
  return NextResponse.json(parsed.data, { headers: { "Cache-Control": "no-store" } });
}
