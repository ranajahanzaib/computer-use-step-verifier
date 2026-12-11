import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Check,
  RefreshCw,
  ShieldAlert,
  Target,
  TimerReset,
} from "lucide-react";
import { motion } from "motion/react";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";

import { ActivityTable } from "@/components/activity-table";
import { PageHeader } from "@/components/page-header";
import { ReviewQueue } from "@/components/review-queue";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type EventRecord, type Metrics } from "@/lib/api";

const DecisionChart = lazy(() =>
  import("@/components/decision-chart").then((module) => ({
    default: module.DecisionChart,
  })),
);

function metricLabel(value: number | undefined): string {
  return value === undefined ? "—" : value.toLocaleString();
}

function buildChart(events: EventRecord[]) {
  const decisions = events.filter((event) => event.kind === "action.decision");
  const grouped = new Map<
    string,
    { ALLOW: number; REAIM: number; ESCALATE: number }
  >();
  for (const event of [...decisions].reverse()) {
    const date = new Date(event.created_at * 1000);
    const key = date.toLocaleDateString([], { month: "short", day: "numeric" });
    const point = grouped.get(key) ?? { ALLOW: 0, REAIM: 0, ESCALATE: 0 };
    const kind = event.payload.decision?.decision;
    if (kind === "ALLOW" || kind === "REAIM" || kind === "ESCALATE")
      point[kind] += 1;
    grouped.set(key, point);
  }
  const entries = [...grouped.entries()];
  return {
    labels: entries.map(([label]) => label),
    allow: entries.map(([, value]) => value.ALLOW),
    reaim: entries.map(([, value]) => value.REAIM),
    escalate: entries.map(([, value]) => value.ESCALATE),
  };
}

function StatCard({
  label,
  value,
  detail,
  icon: Icon,
  tone,
  index,
}: {
  label: string;
  value: string;
  detail: string;
  icon: typeof Activity;
  tone: string;
  index: number;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.045, duration: 0.28 }}
    >
      <Card className="relative overflow-hidden p-4 sm:p-5">
        <div
          className={`absolute right-4 top-4 grid size-8 place-items-center rounded-lg border border-white/[0.06] bg-white/[0.025] ${tone}`}
        >
          <Icon className="size-4" />
        </div>
        <p className="text-xs font-medium text-slate-400">{label}</p>
        <p className="mt-4 text-[30px] font-semibold leading-none tracking-[-0.05em] text-white">
          {value}
        </p>
        <p className="mt-3 text-[11px] text-slate-500">{detail}</p>
      </Card>
    </motion.div>
  );
}

export function OverviewPage() {
  const queryClient = useQueryClient();
  const [metric, setMetric] = useState<Metrics>();
  const [metricsError, setMetricsError] = useState<Error>();
  const [refreshVersion, setRefreshVersion] = useState(0);
  useEffect(() => {
    let active = true;
    const loadMetrics = async () => {
      try {
        const next = await api.metrics();
        if (active) {
          setMetric(next);
          setMetricsError(undefined);
        }
      } catch (error) {
        if (active)
          setMetricsError(
            error instanceof Error
              ? error
              : new Error("Could not load metrics"),
          );
      }
    };
    void loadMetrics();
    const timer = window.setInterval(() => void loadMetrics(), 15_000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [refreshVersion]);
  const events = useQuery({
    queryKey: ["events"],
    queryFn: () => api.events(100),
    refetchInterval: 15_000,
  });
  const escalations = useQuery({
    queryKey: ["escalations", "pending"],
    queryFn: () => api.escalations("pending"),
    refetchInterval: 15_000,
  });
  const chart = useMemo(
    () => buildChart(events.data?.items ?? []),
    [events.data],
  );
  const latest = events.data?.items ?? [];
  const pending = escalations.data?.items ?? [];

  return (
    <div className="mx-auto w-full max-w-[1500px]">
      <PageHeader
        eyebrow="Verification control room"
        title="Overview"
        description="Live decisions, review work, and evidence integrity from the local gateway."
        actions={
          <Button
            variant="outline"
            onClick={() => {
              void queryClient.invalidateQueries();
              setRefreshVersion((version) => version + 1);
            }}
          >
            <RefreshCw className="size-3.5" />
            Refresh data
          </Button>
        }
      />

      {(metricsError || events.isError || escalations.isError) && (
        <div
          role="alert"
          className="mb-5 flex items-center gap-2 rounded-xl border border-rose-300/15 bg-rose-300/[0.06] px-4 py-3 text-sm text-rose-100"
        >
          <ShieldAlert className="size-4 shrink-0" /> The local API could not
          load all dashboard data.{" "}
          <span className="text-rose-200/70">
            {metricsError?.message ??
              events.error?.message ??
              escalations.error?.message}
          </span>
        </div>
      )}

      <section
        aria-label="Verification metrics"
        className="grid grid-cols-2 gap-3 xl:grid-cols-4"
      >
        <StatCard
          label="Decisions evaluated"
          value={metricLabel(metric?.decisions)}
          detail="Persisted decisions"
          icon={Activity}
          tone="text-blue-200"
          index={0}
        />
        <StatCard
          label="Allowed"
          value={metricLabel(metric?.allowed)}
          detail="Grounding and policy checks passed"
          icon={Check}
          tone="text-emerald-200"
          index={1}
        />
        <StatCard
          label="Re-aim required"
          value={metricLabel(metric?.reaimed)}
          detail="No action was auto-corrected"
          icon={Target}
          tone="text-blue-200"
          index={2}
        />
        <StatCard
          label="Escalated"
          value={metricLabel(metric?.escalated)}
          detail={`${pending.length} pending human reviews`}
          icon={ShieldAlert}
          tone="text-amber-200"
          index={3}
        />
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.8fr)]">
        <Card className="min-w-0">
          <CardHeader>
            <div>
              <CardTitle>Decision activity</CardTitle>
              <p className="mt-1 text-xs text-slate-500">
                Daily count from persisted local decisions
              </p>
            </div>
            <Badge tone="neutral">
              <span className="size-1.5 rounded-full bg-emerald-300" /> LIVE
              DATA
            </Badge>
          </CardHeader>
          <CardContent className="pt-3">
            {chart.labels.length ? (
              <Suspense
                fallback={
                  <div className="grid h-[255px] place-items-center text-xs text-slate-500">
                    Loading chart…
                  </div>
                }
              >
                <DecisionChart chart={chart} />
              </Suspense>
            ) : (
              <div className="grid h-[255px] place-items-center text-center text-xs text-slate-500">
                Decision history will appear when proposals are evaluated.
              </div>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Execution boundary</CardTitle>
              <p className="mt-1 text-xs text-slate-500">
                Local gateway posture
              </p>
            </div>
            <Badge tone={metric?.mode === "demo" ? "amber" : "green"}>
              {metric?.mode === "demo" ? "DEMO" : "LOCAL"}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
              <div>
                <p className="text-xs font-medium text-slate-200">
                  Evidence chain
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Local SHA-256 event ledger
                </p>
              </div>
              <Badge tone={metric?.integrity_valid ? "green" : "red"}>
                {metric?.integrity_valid ? "VALID" : "INVALID"}
              </Badge>
            </div>
            <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
              <div>
                <p className="text-xs font-medium text-slate-200">
                  Desktop actuator
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  No input is dispatched
                </p>
              </div>
              <Badge tone="neutral">NOT CONFIGURED</Badge>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-white/[0.025] p-3">
                <div className="flex items-center gap-2 text-slate-500">
                  <ArrowUpRight className="size-3" />
                  <span className="text-[10px] uppercase tracking-wider">
                    Verified
                  </span>
                </div>
                <p className="mt-2 text-xl font-semibold">
                  {metricLabel(metric?.verified)}
                </p>
              </div>
              <div className="rounded-xl bg-white/[0.025] p-3">
                <div className="flex items-center gap-2 text-slate-500">
                  <ArrowDownRight className="size-3" />
                  <span className="text-[10px] uppercase tracking-wider">
                    Not executed
                  </span>
                </div>
                <p className="mt-2 text-xl font-semibold">
                  {metricLabel(metric?.not_executed)}
                </p>
              </div>
            </div>
            <div className="flex items-start gap-2 rounded-lg border border-blue-300/10 bg-blue-300/[0.04] p-3 text-[11px] leading-5 text-blue-100/80">
              <TimerReset className="mt-0.5 size-3.5 shrink-0 text-blue-200" />
              ALLOW only issues a short-lived permit. It does not establish that
              a desktop action or task succeeded.
            </div>
          </CardContent>
        </Card>
      </section>

      <section className="mt-4 grid gap-4 2xl:grid-cols-[minmax(0,1.35fr)_minmax(360px,0.9fr)]">
        <Card className="min-w-0 overflow-hidden">
          <CardHeader>
            <div>
              <CardTitle>Verification activity</CardTitle>
              <p className="mt-1 text-xs text-slate-500">
                Latest decisions and execution outcomes
              </p>
            </div>
            <Link
              to="/evidence"
              className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white"
            >
              Evidence explorer <ArrowUpRight className="size-3.5" />
            </Link>
          </CardHeader>
          <ActivityTable events={latest.slice(0, 8)} />
        </Card>
        <Card className="min-w-0">
          <CardHeader>
            <div>
              <CardTitle>Human review</CardTitle>
              <p className="mt-1 text-xs text-slate-500">
                Action-bound escalation queue
              </p>
            </div>
            <Link
              to="/escalations"
              className="text-xs text-slate-400 hover:text-white"
            >
              View queue
            </Link>
          </CardHeader>
          <CardContent className="max-h-[520px] space-y-3 overflow-y-auto p-4">
            {escalations.isLoading ? (
              <p className="p-4 text-xs text-slate-500">
                Loading pending reviews…
              </p>
            ) : (
              <ReviewQueue items={pending.slice(0, 4)} />
            )}
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
