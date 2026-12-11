import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  CircleAlert,
  Clock3,
  CornerUpLeft,
  ShieldX,
  X,
} from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api, type Escalation } from "@/lib/api";

function expiryLabel(timestamp: number): string {
  const seconds = Math.max(0, Math.round(timestamp - Date.now() / 1000));
  if (seconds === 0) return "expired";
  if (seconds < 60) return `expires in ${seconds}s`;
  return `expires in ${Math.ceil(seconds / 60)}m`;
}

export function ReviewQueue({
  items,
  showClosed = false,
}: {
  items: Escalation[];
  showClosed?: boolean;
}) {
  const queryClient = useQueryClient();
  const review = useMutation({
    mutationFn: ({
      item,
      choice,
    }: {
      item: Escalation;
      choice: "approve" | "reject" | "reaim" | "abort";
    }) => api.review(item, choice),
    onSuccess: async (result) => {
      toast.success(
        result.approval_id
          ? "Approved for fresh re-verification"
          : `Review ${result.status.replaceAll("_", " ")}`,
      );
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["escalations"] }),
        queryClient.invalidateQueries({ queryKey: ["metrics"] }),
        queryClient.invalidateQueries({ queryKey: ["events"] }),
      ]);
    },
    onError: (error) =>
      toast.error(
        error instanceof Error ? error.message : "Review action failed",
      ),
  });

  if (!items.length) {
    return (
      <div className="grid min-h-48 place-items-center px-6 text-center">
        <div>
          <Check className="mx-auto mb-3 size-6 text-emerald-300" />
          <p className="text-sm font-medium text-slate-200">
            {showClosed ? "No reviews recorded" : "Review queue is clear"}
          </p>
          <p className="mt-1 max-w-sm text-xs leading-5 text-slate-500">
            {showClosed
              ? "Escalation history will appear here."
              : "Actions that need an operator decision will appear here."}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {items.map((item) => {
        const proposal = item.payload.proposal;
        const decision = item.payload.decision;
        const target = proposal?.intent?.target;
        const pending = item.status === "pending";
        const isBusy =
          review.isPending && review.variables?.item.id === item.id;
        return (
          <Card key={item.id} className="overflow-hidden">
            <div className="grid gap-4 p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:p-5">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="grid size-8 place-items-center rounded-lg border border-amber-300/15 bg-amber-300/[0.07] text-amber-200">
                    <CircleAlert className="size-4" />
                  </span>
                  <h3 className="text-sm font-semibold capitalize text-slate-100">
                    {proposal?.intent?.operation?.replaceAll("_", " ") ??
                      "Action review"}
                  </h3>
                  <Badge tone={item.approvable ? "amber" : "red"}>
                    {item.approvable ? "Approval required" : "Hard deny"}
                  </Badge>
                  {decision?.risk && <Badge>{decision.risk}</Badge>}
                  {!pending && (
                    <Badge tone="neutral">
                      {item.status.replaceAll("_", " ")}
                    </Badge>
                  )}
                </div>
                <p className="mt-3 text-sm text-slate-300">
                  {decision?.reason ?? "This action needs review."}
                </p>
                <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                  <span>{target?.application ?? "Unknown application"}</span>
                  <span>Target: {target?.label ?? "Unspecified"}</span>
                  <span className="mono">{item.action_id}</span>
                  <span className="inline-flex items-center gap-1">
                    <Clock3 className="size-3" />
                    {expiryLabel(item.expires_at)}
                  </span>
                </div>
              </div>
              {pending && (
                <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                  {item.approvable ? (
                    <Button
                      size="sm"
                      variant="default"
                      disabled={isBusy}
                      onClick={() => review.mutate({ item, choice: "approve" })}
                    >
                      <Check className="size-3.5" /> Approve once
                    </Button>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 rounded-md border border-rose-300/15 px-2.5 py-2 text-[10px] font-semibold uppercase tracking-wider text-rose-200">
                      <ShieldX className="size-3.5" /> Cannot override
                    </span>
                  )}
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={isBusy}
                    aria-label="Request re-aim"
                    onClick={() => review.mutate({ item, choice: "reaim" })}
                  >
                    <CornerUpLeft className="size-3.5" />
                    Re-aim
                  </Button>
                  <Button
                    size="icon"
                    variant="ghost"
                    disabled={isBusy}
                    aria-label="Reject escalation"
                    onClick={() => review.mutate({ item, choice: "reject" })}
                  >
                    <X className="size-4" />
                  </Button>
                </div>
              )}
            </div>
          </Card>
        );
      })}
    </div>
  );
}
