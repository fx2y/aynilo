"use client";

import * as React from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { runLink } from "@/lib/deeplink";
import type { LeaderboardQuery } from "@/lib/schema";

export const dynamic = "force-dynamic";

type SortBy = LeaderboardQuery["sort_by"];

const METRIC_COLS: { key: SortBy; label: string; fmt: (v: number) => string }[] = [
  { key: "score", label: "Score", fmt: (v) => v.toFixed(3) },
  { key: "score_per_dollar", label: "Score/$", fmt: (v) => v.toFixed(2) },
  { key: "score_per_sec", label: "Score/s", fmt: (v) => v.toFixed(4) },
];

function LeaderboardContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const sortBy = (searchParams.get("sort_by") as SortBy | null) ?? "score";
  const dataset = searchParams.get("dataset") ?? undefined;

  const { data, isLoading, error } = useQuery({
    queryKey: ["leaderboard", { sortBy, dataset }],
    queryFn: () => api.leaderboard({ sort_by: sortBy, dataset }),
  });

  function setSort(s: SortBy) {
    const p = new URLSearchParams(searchParams.toString());
    p.set("sort_by", s);
    router.push(`/leaderboard?${p}`);
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 flex-wrap">
        <h1 className="text-xl font-semibold">Leaderboard</h1>
        {dataset && (
          <span className="text-sm text-muted-foreground">dataset: {dataset}</span>
        )}
        {/* Metric toggle – reuses gate algebra outputs per C6.W3.T6 */}
        <div className="flex gap-1 ml-auto">
          {METRIC_COLS.map((m) => (
            <Button
              key={m.key}
              variant={sortBy === m.key ? "default" : "outline"}
              size="sm"
              onClick={() => setSort(m.key)}
            >
              {m.label}
            </Button>
          ))}
        </div>
      </div>

      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {error && <p className="text-sm text-destructive">Failed to load leaderboard.</p>}

      {data && (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-8">#</TableHead>
              <TableHead>Run</TableHead>
              <TableHead>Model</TableHead>
              <TableHead>Dataset</TableHead>
              <TableHead className="text-right">Score</TableHead>
              <TableHead className="text-right">Score/$</TableHead>
              <TableHead className="text-right">Score/s</TableHead>
              <TableHead className="text-right">Cost</TableHead>
              <TableHead className="text-right">Latency</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.length === 0 && (
              <TableRow>
                <TableCell colSpan={9} className="text-center text-muted-foreground">
                  No entries found.
                </TableCell>
              </TableRow>
            )}
            {data.items.map((entry, idx) => {
              // Reuse econ algebra exactly per S6.16: never duplicate formulas
              const econ = {
                score: entry.score,
                cost_usd: entry.cost_usd,
                latency_s: entry.latency_s,
                score_per_dollar: entry.score_per_dollar,
                score_per_sec: entry.score_per_sec,
              };
              return (
                <TableRow key={entry.run_id} className={idx === 0 ? "bg-primary/5" : ""}>
                  <TableCell className="text-muted-foreground">{idx + 1}</TableCell>
                  <TableCell>
                    <Link href={runLink(entry.run_id)} className="font-mono text-xs underline">
                      {entry.run_id}
                    </Link>
                  </TableCell>
                  <TableCell className="text-sm">{econ.cost_usd !== undefined ? entry.model : entry.model}</TableCell>
                  <TableCell className="text-sm text-muted-foreground">{entry.dataset ?? "—"}</TableCell>
                  <TableCell className="text-right font-medium">{econ.score.toFixed(3)}</TableCell>
                  <TableCell className="text-right">{econ.score_per_dollar.toFixed(2)}</TableCell>
                  <TableCell className="text-right">{econ.score_per_sec.toFixed(4)}</TableCell>
                  <TableCell className="text-right text-muted-foreground">
                    ${econ.cost_usd.toFixed(4)}
                  </TableCell>
                  <TableCell className="text-right text-muted-foreground">
                    {econ.latency_s.toFixed(1)}s
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      )}
    </div>
  );
}

export default function LeaderboardPage() {
  return (
    <React.Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
      <LeaderboardContent />
    </React.Suspense>
  );
}
