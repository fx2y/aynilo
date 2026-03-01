/**
 * Server-side upstream fetch client.
 * All calls to the RUNS_API backend go through here.
 * Never import this from client components.
 */
import { getCfg } from "@/lib/config";
import { ApiError } from "@/lib/api/client";

export async function upstreamFetch<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const url = `${getCfg().RUNS_API}${path}`;
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Encoding": "gzip",
    Authorization: `Bearer ${getCfg().RUNS_API_TOKEN}`,
    ...(init.headers as Record<string, string>),
  };
  const res = await fetch(url, { ...init, headers, cache: "no-store" });
  if (!res.ok) {
    throw new ApiError(res.status, "UPSTREAM_ERROR", `Upstream ${path}: HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}
