import { NextResponse } from "next/server";
import { TraceSpecSchema } from "@/lib/schema";
import { upstreamFetch } from "@/lib/api/upstream";
import { upstreamSchemaError, upstreamFetchError, notFoundError } from "@/lib/errors";
import { ApiError } from "@/lib/api/client";

export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
): Promise<NextResponse> {
  const { id } = await params;
  if (!id) return notFoundError("run");

  let raw: unknown;
  try {
    raw = await upstreamFetch(`/runs/${encodeURIComponent(id)}`);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) return notFoundError("run");
    return upstreamFetchError(`Failed to fetch run ${id}`);
  }

  const parsed = TraceSpecSchema.safeParse(raw);
  if (!parsed.success) return upstreamSchemaError(parsed.error.flatten());
  return NextResponse.json(parsed.data, { headers: { "Cache-Control": "no-store" } });
}
