/** Facet keys for global search/filter. Used in URL params and FacetChips. */
export type FacetKey = "dataset" | "agent" | "model" | "status";

export interface FacetFilter {
  dataset?: string;
  agent?: string;
  model?: string;
  status?: string;
}
