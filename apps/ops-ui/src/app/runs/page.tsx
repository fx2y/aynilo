"use client";

import * as React from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  // Table components used in non-virtual fallback path via renderRow inline div
} from "@/components/ui/table";
import { VirtualList } from "@/components/virtual/virtual-list";
import { useListKeyboardNav } from "@/hooks/use-keyboard-nav";
import { runLink } from "@/lib/deeplink";
import type { RunListItem } from "@/lib/schema";

export const dynamic = "force-dynamic";

const STATUS_VARIANT: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
  done: "default",
  running: "outline",
  error: "destructive",
  pending: "secondary",
  cancelled: "secondary",
};

const FACET_KEYS = ["dataset", "agent", "model", "status"] as const;

function RunsContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const dataset = searchParams.get("dataset") ?? undefined;
  const agent = searchParams.get("agent") ?? undefined;
  const model = searchParams.get("model") ?? undefined;
  const status = searchParams.get("status") as "pending" | "running" | "done" | "error" | "cancelled" | undefined ?? undefined;
  const cursor = searchParams.get("cursor") ?? undefined;
  const sort = (searchParams.get("sort") ?? "desc") as "asc" | "desc";

  const [selectedIndex, setSelectedIndex] = React.useState(-1);

  const { data, isLoading, error } = useQuery({
    queryKey: ["runs", { dataset, agent, model, status, cursor, sort }],
    queryFn: () => api.runs({ dataset, agent, model, status, cursor, sort }),
  });

  const items = React.useMemo(() => data?.items ?? [], [data?.items]);

  // j/k keyboard nav; only wires list-level shortcuts
  useListKeyboardNav({ count: items.length, selectedIndex, onSelectIndex: setSelectedIndex });

  // Open selected run on Enter
  React.useEffect(() => {
    function handle(e: KeyboardEvent) {
      const tag = (document.activeElement as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") return;
      if (e.key === "Enter" && selectedIndex >= 0 && items[selectedIndex]) {
        router.push(runLink(items[selectedIndex]!.run_id));
      }
    }
    document.addEventListener("keydown", handle);
    return () => document.removeEventListener("keydown", handle);
  }, [selectedIndex, items, router]);

  function setParam(key: string, value: string | undefined) {
    const p = new URLSearchParams(searchParams.toString());
    if (value) p.set(key, value); else p.delete(key);
    p.delete("cursor"); // reset pagination on filter change
    router.push(`/runs?${p}`);
  }

  function navigate(c: string | null | undefined) {
    const p = new URLSearchParams(searchParams.toString());
    if (c) p.set("cursor", c); else p.delete("cursor");
    router.push(`/runs?${p}`);
  }

  const LARGE = items.length > 200;

  const renderRow = (item: RunListItem, idx: number, isSelected: boolean) => (
    <Link
      href={runLink(item.run_id)}
      className={`flex items-center gap-3 px-2 text-xs border-b hover:bg-accent transition-colors ${isSelected ? "bg-accent" : ""}`}
      style={{ height: 28 }}
    >
      <span className="w-5 shrink-0 text-muted-foreground">{idx + 1}</span>
      <Badge variant={STATUS_VARIANT[item.status] ?? "secondary"} className="shrink-0">
        {item.status}
      </Badge>
      <span className="font-mono truncate flex-1">{item.run_id}</span>
      <span className="text-muted-foreground truncate w-28">{item.model ?? ""}</span>
      <span className="text-muted-foreground truncate w-24">{item.dataset ?? ""}</span>
      <span className="w-14 text-right">{item.score?.toFixed(3) ?? "—"}</span>
      <span className="w-16 text-right text-muted-foreground">
        {item.cost_usd !== undefined ? `$${item.cost_usd.toFixed(4)}` : "—"}
      </span>
      <span className="w-14 text-right text-muted-foreground">
        {item.latency_s !== undefined ? `${item.latency_s.toFixed(1)}s` : "—"}
      </span>
    </Link>
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 flex-wrap">
        <h1 className="text-xl font-semibold mr-2">Runs</h1>
        {FACET_KEYS.map((key) => {
          const val = searchParams.get(key);
          if (!val) return null;
          return (
            <button
              key={key}
              onClick={() => setParam(key, undefined)}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs bg-secondary text-secondary-foreground hover:bg-destructive/10"
            >
              <span className="font-medium">{key}:</span>
              <span>{val}</span>
              <span>×</span>
            </button>
          );
        })}
        <Button
          variant="ghost"
          size="sm"
          className="ml-auto"
          onClick={() => setParam("sort", sort === "desc" ? "asc" : "desc")}
        >
          {sort === "desc" ? "↓ Newest" : "↑ Oldest"}
        </Button>
      </div>

      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {error && <p className="text-sm text-destructive">Failed to load runs.</p>}

      {data && (
        <>
          {/* Column header */}
          <div className="flex items-center gap-3 px-2 text-xs text-muted-foreground border-b py-1 font-medium">
            <span className="w-5">#</span>
            <span className="w-14">Status</span>
            <span className="flex-1">Run ID</span>
            <span className="w-28">Model</span>
            <span className="w-24">Dataset</span>
            <span className="w-14 text-right">Score</span>
            <span className="w-16 text-right">Cost</span>
            <span className="w-14 text-right">Latency</span>
          </div>

          {LARGE ? (
            <VirtualList
              items={items}
              estimateSize={() => 28}
              renderItem={renderRow}
              selectedIndex={selectedIndex}
              onSelectIndex={setSelectedIndex}
              containerClassName="h-[calc(100vh-200px)]"
            />
          ) : (
            <div className="border rounded-md overflow-hidden">
              {items.length === 0 ? (
                <p className="text-center text-sm text-muted-foreground p-4">No runs found.</p>
              ) : (
                items.map((item, idx) => renderRow(item, idx, idx === selectedIndex))
              )}
            </div>
          )}

          <div className="flex gap-2 pt-2 text-sm text-muted-foreground">
            {cursor && (
              <Button variant="outline" size="sm" onClick={() => navigate(undefined)}>
                ← First
              </Button>
            )}
            {data.next_cursor && (
              <Button variant="outline" size="sm" onClick={() => navigate(data.next_cursor)}>
                Next →
              </Button>
            )}
            {data.total !== undefined && (
              <span className="ml-auto self-center">{data.total} total</span>
            )}
          </div>
        </>
      )}
    </div>
  );
}

export default function RunsPage() {
  return (
    <React.Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
      <RunsContent />
    </React.Suspense>
  );
}
