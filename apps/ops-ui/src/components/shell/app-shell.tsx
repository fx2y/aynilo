"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { GlobalSearch, FacetChips } from "@/components/search/global-search";
import { useGlobalShortcuts } from "@/hooks/use-keyboard-nav";
import type { FacetFilter } from "@/lib/facets";

const NAV_LINKS = [
  { href: "/tasksets", label: "Tasksets" },
  { href: "/runs", label: "Runs" },
  { href: "/leaderboard", label: "Leaderboard" },
  { href: "/compare", label: "Compare", ariaLabel: "Open diff workspace" },
];

/** Grafana dashboard nav links gated by NEXT_PUBLIC_GRAFANA_URL. */
const GRAFANA_NAV = process.env.NEXT_PUBLIC_GRAFANA_URL
  ? [
      { href: `${process.env.NEXT_PUBLIC_GRAFANA_URL}/d/throughput`, label: "Throughput ↗", external: true },
      { href: `${process.env.NEXT_PUBLIC_GRAFANA_URL}/d/failure_taxonomy`, label: "Failures ↗", external: true },
      { href: `${process.env.NEXT_PUBLIC_GRAFANA_URL}/d/judge_variance`, label: "Variance ↗", external: true },
    ]
  : [];

/** Root application shell: nav + global search + facet chips. */
export function AppShell({ children }: { children: React.ReactNode }) {
  const [searchOpen, setSearchOpen] = React.useState(false);
  const [facets, setFacets] = React.useState<FacetFilter>({});
  const router = useRouter();

  // Register Ctrl+K / ⌘K to open search
  React.useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        setSearchOpen((o) => !o);
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, []);

  // Global expert shortcuts: / y r g+key
  useGlobalShortcuts({
    onOpenSearch: () => setSearchOpen(true),
    onNavigate: (path) => router.push(path),
  });

  function setFacet(key: keyof FacetFilter, value: string | undefined) {
    setFacets((prev) => ({ ...prev, [key]: value }));
  }

  return (
    <>
      <GlobalSearch open={searchOpen} onOpenChange={setSearchOpen} />
      <div className="min-h-screen flex flex-col">
        <header className="border-b bg-background sticky top-0 z-40">
          <div className="flex items-center gap-4 px-4 h-14">
            <Link href="/" className="font-semibold text-sm">
              Ops UI
            </Link>
            <nav className="flex gap-1">
              {NAV_LINKS.map((l) => (
                <Link
                  key={l.href}
                  href={l.href}
                  aria-label={l.ariaLabel}
                  className="px-3 py-1.5 rounded-md text-sm text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
                >
                  {l.label}
                </Link>
              ))}
              {GRAFANA_NAV.map((l) => (
                <a
                  key={l.href}
                  href={l.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="px-3 py-1.5 rounded-md text-xs text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
                >
                  {l.label}
                </a>
              ))}
            </nav>
            <div className="ml-auto flex items-center gap-2">
              <FacetChips facets={facets} onChange={setFacet} />
              <button
                onClick={() => setSearchOpen(true)}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-md border text-sm text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
                aria-label="Open search (Ctrl+K)"
              >
                <span>Search</span>
                <kbd className="text-xs bg-muted px-1 rounded">⌘K</kbd>
              </button>
            </div>
          </div>
        </header>
        <main className="flex-1 container mx-auto px-4 py-6">{children}</main>
      </div>
    </>
  );
}
