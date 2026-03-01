/**
 * Deterministic cache key utilities for compare and other cacheable endpoints.
 * Keys are canonical (sorted params) so same inputs always produce same key.
 */

/** Canonical compare cache key: sorted base+cand, changed_only normalized. */
export function compareCacheKey(base: string, cand: string, changed_only = true): string {
  const params = new URLSearchParams({
    base: base < cand ? base : cand,
    cand: base < cand ? cand : base,
    changed_only: String(changed_only),
  });
  return `compare:${params.toString()}`;
}

/** Seconds for short-lived cache on compare responses. */
export const COMPARE_REVALIDATE_S = 60;
