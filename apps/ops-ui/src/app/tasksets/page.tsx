"use client";

import * as React from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";

export const dynamic = "force-dynamic";

function TasksetsContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const cursor = searchParams.get("cursor") ?? undefined;

  const { data, isLoading, error } = useQuery({
    queryKey: ["tasksets", { cursor }],
    queryFn: () => api.tasksets({ cursor, limit: 50 }),
  });

  function navigate(c: string | null | undefined) {
    const p = new URLSearchParams();
    if (c) p.set("cursor", c);
    router.push(`/tasksets?${p}`);
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Tasksets</h1>
        {data?.total !== undefined && (
          <span className="text-sm text-muted-foreground">{data.total} total</span>
        )}
      </div>

      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {error && <p className="text-sm text-destructive">Failed to load tasksets.</p>}

      {data && (
        <>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Dataset</TableHead>
                <TableHead>Taskset ID</TableHead>
                <TableHead>Version</TableHead>
                <TableHead>Include</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5} className="text-center text-muted-foreground">
                    No tasksets found.
                  </TableCell>
                </TableRow>
              )}
              {data.items.map((ts) => (
                <TableRow key={ts.taskset_id}>
                  <TableCell className="font-medium">{ts.name}</TableCell>
                  <TableCell className="text-sm font-mono">{ts.dataset_ref}</TableCell>
                  <TableCell className="text-xs font-mono text-muted-foreground">{ts.taskset_id}</TableCell>
                  <TableCell>
                    <Badge variant="secondary">{ts.schema_version}</Badge>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {ts.include.join(", ") || "*"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          <div className="flex gap-2">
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
          </div>
        </>
      )}
    </div>
  );
}

export default function TasksetsPage() {
  return (
    <React.Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
      <TasksetsContent />
    </React.Suspense>
  );
}
