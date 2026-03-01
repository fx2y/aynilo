"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import {
  CommandDialog, CommandEmpty, CommandGroup, CommandInput,
  CommandItem, CommandList,
} from "@/components/ui/command";
import type { FacetFilter } from "@/lib/facets";

interface SearchResult {
  id: string;
  label: string;
  href: string;
  kind: "run" | "trace" | "taskset";
}

interface GlobalSearchProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** Global command-palette search. Opens via Ctrl+K / shortcut. */
export function GlobalSearch({ open, onOpenChange }: GlobalSearchProps) {
  const router = useRouter();
  const [query, setQuery] = React.useState("");
  const [results, setResults] = React.useState<SearchResult[]>([]);

  // Debounced search against /api/search (progressive enhancement)
  React.useEffect(() => {
    if (!query) { setResults([]); return; }
    const timer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/search?q=${encodeURIComponent(query)}&limit=10`);
        if (res.ok) {
          const data = (await res.json()) as SearchResult[];
          setResults(data);
        }
      } catch {
        setResults([]);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [query]);

  function select(href: string) {
    onOpenChange(false);
    router.push(href);
  }

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange}>
      <CommandInput
        placeholder="Search runs, traces, tasksets…"
        value={query}
        onValueChange={setQuery}
      />
      <CommandList>
        <CommandEmpty>No results found.</CommandEmpty>
        {results.length > 0 && (
          <CommandGroup heading="Results">
            {results.map((r) => (
              <CommandItem key={r.id} onSelect={() => select(r.href)}>
                <span className="text-xs text-muted-foreground mr-2">[{r.kind}]</span>
                {r.label}
              </CommandItem>
            ))}
          </CommandGroup>
        )}
        <CommandGroup heading="Navigation">
          <CommandItem onSelect={() => select("/tasksets")}>Go to Tasksets</CommandItem>
          <CommandItem onSelect={() => select("/runs")}>Go to Runs</CommandItem>
          <CommandItem onSelect={() => select("/leaderboard")}>Go to Leaderboard</CommandItem>
          <CommandItem onSelect={() => select("/compare")}>Go to Compare</CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}

interface FacetChipsProps {
  facets: FacetFilter;
  onChange: (key: keyof FacetFilter, value: string | undefined) => void;
}

const FACET_LABELS: Record<keyof FacetFilter, string> = {
  dataset: "dataset",
  agent: "agent",
  model: "model",
  status: "status",
};

/** Minimal facet chips displayed in the shell header. */
export function FacetChips({ facets, onChange }: FacetChipsProps) {
  const active = Object.entries(facets).filter(([, v]) => v) as [keyof FacetFilter, string][];
  if (active.length === 0) return null;
  return (
    <div className="flex gap-1 flex-wrap">
      {active.map(([key, val]) => (
        <button
          key={key}
          onClick={() => onChange(key, undefined)}
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs bg-secondary text-secondary-foreground hover:bg-destructive/10 transition-colors"
          aria-label={`Remove ${FACET_LABELS[key]} filter`}
        >
          <span className="font-medium">{FACET_LABELS[key]}:</span>
          <span>{val}</span>
          <span>×</span>
        </button>
      ))}
    </div>
  );
}
