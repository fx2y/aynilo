import { NextResponse } from "next/server";

export interface ApiError {
  error: string;
  code: string;
  details?: unknown;
}

/** Normalized 502 for upstream schema failures */
export function upstreamSchemaError(details?: unknown): NextResponse<ApiError> {
  return NextResponse.json(
    { error: "Upstream schema validation failed", code: "SCHEMA_MISMATCH", details },
    { status: 502 }
  );
}

/** Normalized 400 for invalid query params */
export function queryParamError(details?: unknown): NextResponse<ApiError> {
  return NextResponse.json(
    { error: "Invalid query parameters", code: "BAD_REQUEST", details },
    { status: 400 }
  );
}

/** Normalized 502 for upstream connectivity failures */
export function upstreamFetchError(message?: string): NextResponse<ApiError> {
  return NextResponse.json(
    { error: message ?? "Upstream fetch failed", code: "UPSTREAM_ERROR" },
    { status: 502 }
  );
}

/** Normalized 404 */
export function notFoundError(resource: string): NextResponse<ApiError> {
  return NextResponse.json(
    { error: `${resource} not found`, code: "NOT_FOUND" },
    { status: 404 }
  );
}

/** Normalized 500 */
export function internalError(message?: string): NextResponse<ApiError> {
  return NextResponse.json(
    { error: message ?? "Internal server error", code: "INTERNAL_ERROR" },
    { status: 500 }
  );
}
