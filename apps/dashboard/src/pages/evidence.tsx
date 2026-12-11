import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, Database, Hash, Search } from "lucide-react";
import { useMemo, useState } from "react";

import { ActivityTable } from "@/components/activity-table";
import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";

export function EvidencePage() {
  const [filter, setFilter] = useState("");
  const events = useQuery({
    queryKey: ["events"],
    queryFn: () => api.events(500),
    refetchInterval: 15_000,
  });
  const integrity = useQuery({
    queryKey: ["evidence"],
    queryFn: api.evidence,
    refetchInterval: 15_000,
  });
  const rows = useMemo(
    () =>
      (events.data?.items ?? []).filter((event) => {
        const searchable =
          `${event.kind} ${event.run_id ?? ""} ${JSON.stringify(event.payload)}`.toLowerCase();
        return searchable.includes(filter.toLowerCase());
      }),
    [events.data, filter],
  );

  return (
    <div className="mx-auto w-full max-w-[1500px]">
      <PageHeader
        eyebrow="Evidence explorer"
        title="Event ledger"
        description="Inspect action decisions and outcomes recorded in the local, hash-linked event history."
      />
      {(events.isError || integrity.isError) && (
        <p
          role="alert"
          className="mb-4 rounded-lg border border-rose-300/15 bg-rose-300/[0.06] p-3 text-sm text-rose-100"
        >
          {events.error?.message ?? integrity.error?.message}
        </p>
      )}
      <section className="grid gap-3 sm:grid-cols-3">
        <Card className="flex items-center gap-3 p-4">
          <span className="grid size-9 place-items-center rounded-lg bg-blue-300/10 text-blue-200">
            <Database className="size-4" />
          </span>
          <div>
            <p className="text-[10px] uppercase tracking-wider text-slate-500">
              Events loaded
            </p>
            <p className="mt-1 text-lg font-semibold">
              {integrity.data?.events ?? "—"}
            </p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-4">
          <span
            className={`grid size-9 place-items-center rounded-lg ${integrity.data?.valid ? "bg-emerald-300/10 text-emerald-200" : "bg-rose-300/10 text-rose-200"}`}
          >
            <BadgeCheck className="size-4" />
          </span>
          <div>
            <p className="text-[10px] uppercase tracking-wider text-slate-500">
              Chain integrity
            </p>
            <p className="mt-1 text-lg font-semibold">
              {integrity.isLoading
                ? "Checking…"
                : integrity.data?.valid
                  ? "Verified"
                  : "Invalid"}
            </p>
          </div>
        </Card>
        <Card className="flex items-center gap-3 p-4">
          <span className="grid size-9 place-items-center rounded-lg bg-slate-300/10 text-slate-300">
            <Hash className="size-4" />
          </span>
          <div>
            <p className="text-[10px] uppercase tracking-wider text-slate-500">
              Evidence scope
            </p>
            <p className="mt-1 text-lg font-semibold">Local only</p>
          </div>
        </Card>
      </section>
      <Card className="mt-4 overflow-hidden">
        <CardHeader>
          <div>
            <CardTitle>Persisted event stream</CardTitle>
            <p className="mt-1 text-xs text-slate-500">
              Event payloads are locally retained; screenshot bytes are not
              stored in this version.
            </p>
          </div>
          <Badge tone={integrity.data?.valid ? "green" : "red"}>
            {integrity.data?.valid ? "CHAIN VALID" : "CHAIN INVALID"}
          </Badge>
        </CardHeader>
        <CardContent className="border-b border-white/[0.06] py-3">
          <label className="relative block max-w-xl">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" />
            <Input
              aria-label="Search events"
              placeholder="Search event type, run ID, action, reason…"
              value={filter}
              onChange={(event) => setFilter(event.currentTarget.value)}
              className="pl-9"
            />
          </label>
        </CardContent>
        {events.isLoading ? (
          <p className="p-6 text-sm text-slate-500">Loading evidence…</p>
        ) : (
          <ActivityTable events={rows} />
        )}
      </Card>
      <div className="mt-4 flex items-start gap-3 rounded-xl border border-amber-200/10 bg-amber-200/[0.04] p-4 text-xs leading-5 text-amber-100/70">
        <Hash className="mt-0.5 size-4 shrink-0 text-amber-200" />
        <p>
          Hash chaining detects accidental event changes. It is not a digital
          signature or immutable storage: a process with database write access
          can rewrite events and recompute the chain.
        </p>
      </div>
    </div>
  );
}
