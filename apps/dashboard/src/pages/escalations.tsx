import { useQuery } from "@tanstack/react-query";
import { Clock3, ListChecks, Search } from "lucide-react";
import { useMemo, useState } from "react";

import { PageHeader } from "@/components/page-header";
import { ReviewQueue } from "@/components/review-queue";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";

export function EscalationsPage() {
  const [filter, setFilter] = useState("");
  const query = useQuery({
    queryKey: ["escalations"],
    queryFn: () => api.escalations(),
    refetchInterval: 15_000,
  });
  const items = query.data?.items ?? [];
  const pending = items.filter((item) => item.status === "pending");
  const history = items.filter((item) => item.status !== "pending");
  const visibleHistory = useMemo(
    () =>
      history.filter((item) => {
        const target = item.payload.proposal?.intent?.target;
        const content = [
          item.action_id,
          item.status,
          item.payload.proposal?.intent?.operation,
          target?.label,
          item.payload.decision?.reason,
        ]
          .join(" ")
          .toLowerCase();
        return content.includes(filter.toLowerCase());
      }),
    [filter, history],
  );

  return (
    <div className="mx-auto w-full max-w-[1500px]">
      <PageHeader
        eyebrow="Operator workspace"
        title="Escalations"
        description="Review consequential or policy-gated proposals. An approval authorizes only fresh re-verification of the same action and observation."
      />
      {query.isError && (
        <p
          role="alert"
          className="mb-4 rounded-lg border border-rose-300/15 bg-rose-300/[0.06] p-3 text-sm text-rose-100"
        >
          {query.error.message}
        </p>
      )}
      <section className="grid grid-cols-2 gap-3 lg:grid-cols-3">
        <Card className="p-4">
          <p className="text-xs text-slate-500">Pending</p>
          <p className="mt-2 text-2xl font-semibold text-amber-100">
            {query.isLoading ? "—" : pending.length}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-slate-500">Approvable</p>
          <p className="mt-2 text-2xl font-semibold text-slate-100">
            {pending.filter((item) => item.approvable).length}
          </p>
        </Card>
        <Card className="col-span-2 p-4 lg:col-span-1">
          <p className="text-xs text-slate-500">Historical reviews</p>
          <p className="mt-2 text-2xl font-semibold text-slate-100">
            {history.length}
          </p>
        </Card>
      </section>

      <Card className="mt-4">
        <CardHeader>
          <div>
            <CardTitle>Pending review</CardTitle>
            <p className="mt-1 text-xs text-slate-500">
              Approvals expire after five minutes and never dispatch input.
            </p>
          </div>
          <Badge tone={pending.length ? "amber" : "green"}>
            <Clock3 className="size-3" />
            {pending.length} OPEN
          </Badge>
        </CardHeader>
        <CardContent className="space-y-3 p-4 sm:p-5">
          {query.isLoading ? (
            <p className="p-4 text-sm text-slate-500">Loading review queue…</p>
          ) : (
            <ReviewQueue items={pending} />
          )}
        </CardContent>
      </Card>

      <Card className="mt-4">
        <CardHeader>
          <div>
            <CardTitle>Review history</CardTitle>
            <p className="mt-1 text-xs text-slate-500">
              Completed, rejected, expired, or re-aimed escalations
            </p>
          </div>
          <ListChecks className="size-4 text-slate-500" />
        </CardHeader>
        <CardContent className="space-y-3 p-4 sm:p-5">
          <label className="relative block max-w-lg">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" />
            <Input
              aria-label="Filter review history"
              placeholder="Filter by target, action, status…"
              value={filter}
              onChange={(event) => setFilter(event.currentTarget.value)}
              className="pl-9"
            />
          </label>
          {query.isLoading ? (
            <p className="p-3 text-xs text-slate-500">Loading history…</p>
          ) : (
            <ReviewQueue items={visibleHistory} showClosed />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
