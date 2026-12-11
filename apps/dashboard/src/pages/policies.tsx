import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  BookOpen,
  CircleCheck,
  LockKeyhole,
  ShieldAlert,
} from "lucide-react";
import { motion } from "motion/react";

import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

export function PoliciesPage() {
  const query = useQuery({
    queryKey: ["policies"],
    queryFn: api.policies,
    refetchInterval: 30_000,
  });
  const data = query.data;
  const active = data?.items.find(
    (policy) =>
      policy.id === data.active?.id && policy.version === data.active?.version,
  );

  return (
    <div className="mx-auto w-full max-w-[1300px]">
      <PageHeader
        eyebrow="Policy engine"
        title="Policies"
        description="Inspect active policy versions and the rules that shape local action decisions."
        actions={
          <Button variant="outline" asChild>
            <a href="/docs" target="_blank" rel="noreferrer">
              <BookOpen className="size-3.5" />
              API reference
            </a>
          </Button>
        }
      />
      {query.isError && (
        <p
          role="alert"
          className="mb-4 rounded-lg border border-rose-300/15 bg-rose-300/[0.06] p-3 text-sm text-rose-100"
        >
          {query.error.message}
        </p>
      )}
      <Card className="overflow-hidden">
        <CardHeader>
          <div>
            <CardTitle>Active policy</CardTitle>
            <p className="mt-1 text-xs text-slate-500">
              The local gateway is authoritative for each verification decision.
            </p>
          </div>
          <Badge tone={active ? "green" : "red"}>
            <CircleCheck className="size-3" />
            {active ? "ACTIVE" : "NO POLICY"}
          </Badge>
        </CardHeader>
        <CardContent>
          {query.isLoading ? (
            <p className="text-sm text-slate-500">Loading policies…</p>
          ) : active ? (
            <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_270px]">
              <div>
                <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
                  <h2 className="text-2xl font-semibold tracking-tight text-white">
                    {active.name}
                  </h2>
                  <span className="mono text-xs text-slate-500">
                    {active.id} · v{active.version}
                  </span>
                </div>
                <p className="mt-2 text-sm text-slate-400">
                  {active.rules.length} configured rules. Matching hard-deny
                  rules take precedence over allow rules.
                </p>
                <div className="mt-5 space-y-2">
                  {active.rules.map((rule, index) => {
                    const tone =
                      rule.effect === "deny"
                        ? "red"
                        : rule.effect === "require_approval"
                          ? "amber"
                          : "green";
                    const iconColor =
                      rule.effect === "deny"
                        ? "text-rose-200"
                        : rule.effect === "require_approval"
                          ? "text-amber-200"
                          : "text-emerald-200";
                    const icon =
                      rule.effect === "deny" ? (
                        <ShieldAlert className="size-4" />
                      ) : rule.effect === "require_approval" ? (
                        <LockKeyhole className="size-4" />
                      ) : (
                        <CircleCheck className="size-4" />
                      );
                    const conditions = [
                      rule.when.application && `App: ${rule.when.application}`,
                      rule.when.operation &&
                        `Operation: ${rule.when.operation}`,
                      rule.when.risks?.length &&
                        `Risk: ${rule.when.risks.join(", ")}`,
                    ].filter(Boolean);
                    return (
                      <motion.div
                        key={rule.id}
                        initial={{ opacity: 0, x: -6 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: index * 0.035 }}
                        className="grid gap-3 rounded-xl border border-white/[0.06] bg-white/[0.018] p-4 sm:grid-cols-[minmax(0,1fr)_auto]"
                      >
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className={iconColor}>{icon}</span>
                            <h3 className="text-sm font-medium text-slate-100">
                              {rule.id.replaceAll("-", " ")}
                            </h3>
                            <Badge tone={tone}>
                              {rule.effect.replaceAll("_", " ")}
                            </Badge>
                          </div>
                          <p className="mt-2 text-xs leading-5 text-slate-400">
                            {rule.explanation}
                          </p>
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {conditions.length ? (
                              conditions.map((condition) => (
                                <span
                                  key={condition}
                                  className="rounded-md bg-white/[0.04] px-2 py-1 text-[10px] text-slate-500"
                                >
                                  {condition}
                                </span>
                              ))
                            ) : (
                              <span className="text-[10px] text-slate-500">
                                Matches any proposal not caught by another rule
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="mono self-start text-[10px] text-slate-600">
                          RULE {String(index + 1).padStart(2, "0")}
                        </div>
                      </motion.div>
                    );
                  })}
                </div>
              </div>
              <aside className="h-fit rounded-xl border border-white/[0.06] bg-[#0b111a] p-4">
                <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                  Default behavior
                </p>
                <div className="mt-3 flex items-center gap-2">
                  <Badge
                    tone={
                      active.default_effect === "deny"
                        ? "red"
                        : active.default_effect === "allow"
                          ? "green"
                          : "amber"
                    }
                  >
                    {active.default_effect.replaceAll("_", " ")}
                  </Badge>
                  <ArrowRight className="size-3.5 text-slate-600" />
                </div>
                <p className="mt-3 text-xs leading-5 text-slate-500">
                  Unmatched actions follow this default. R4 and unknown-risk
                  actions still require human review.
                </p>
                <div className="mt-5 border-t border-white/[0.06] pt-4">
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">
                    Version is immutable
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    New versions are created separately and activated explicitly
                    through the API.
                  </p>
                </div>
              </aside>
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              No active policy is configured in the local gateway.
            </p>
          )}
        </CardContent>
      </Card>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {(data?.items ?? [])
          .filter(
            (policy) =>
              policy.id !== active?.id || policy.version !== active.version,
          )
          .map((policy) => (
            <Card key={`${policy.id}:${policy.version}`} className="p-4">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <p className="font-medium text-slate-200">{policy.name}</p>
                  <p className="mono mt-1 text-[10px] text-slate-500">
                    {policy.id} · v{policy.version}
                  </p>
                </div>
                <Badge>INACTIVE</Badge>
              </div>
            </Card>
          ))}
      </div>
    </div>
  );
}
