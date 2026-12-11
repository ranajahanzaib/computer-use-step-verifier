import { stockFeatures, useTable, type ColumnDef } from "@tanstack/react-table";
import { ArrowUpRight, Clock3, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { EventRecord } from "@/lib/api";

function timeLabel(timestamp: number): string {
  return new Date(timestamp * 1000).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function decisionTone(
  decision?: string,
): "green" | "blue" | "amber" | "neutral" {
  if (decision === "ALLOW") return "green";
  if (decision === "REAIM") return "blue";
  if (decision === "ESCALATE") return "amber";
  return "neutral";
}

export function ActivityTable({ events }: { events: EventRecord[] }) {
  const rows = events.filter(
    (event) =>
      event.kind === "action.decision" || event.kind === "action.outcome",
  );
  const columns: ColumnDef<typeof stockFeatures, EventRecord>[] = [
    {
      id: "action",
      header: "ACTION / TARGET",
      cell: ({ row }) => {
        const event = row.original;
        const proposal = event.payload.proposal;
        const action =
          proposal?.intent?.operation?.replaceAll("_", " ") ??
          "Execution outcome";
        const target =
          proposal?.intent?.target?.label ??
          event.payload.outcome ??
          "Recorded event";
        const application =
          proposal?.intent?.target?.application ?? "Local gateway";
        return (
          <div className="min-w-0">
            <div className="truncate font-medium capitalize text-slate-100">
              {action} <span className="text-slate-500">·</span> {target}
            </div>
            <div className="mt-1 truncate text-xs text-slate-500">
              {application} <span className="text-slate-700">/</span>{" "}
              {proposal?.run_id ?? "system"}
            </div>
          </div>
        );
      },
    },
    {
      id: "decision",
      header: "RESULT",
      cell: ({ row }) => {
        const decision = row.original.payload.decision?.decision;
        const outcome = row.original.payload.outcome;
        return decision ? (
          <Badge tone={decisionTone(decision)}>{decision}</Badge>
        ) : (
          <Badge>{outcome ?? "EVENT"}</Badge>
        );
      },
    },
    {
      id: "reason",
      header: "EVIDENCE",
      cell: ({ row }) => (
        <span className="line-clamp-2 text-xs text-slate-400">
          {row.original.payload.decision?.reason ??
            row.original.kind.replaceAll(".", " ")}
        </span>
      ),
    },
    {
      id: "time",
      header: "TIME",
      cell: ({ row }) => (
        <span className="mono whitespace-nowrap text-[11px] text-slate-500">
          {timeLabel(row.original.created_at)}
        </span>
      ),
    },
  ];
  const table = useTable({ features: stockFeatures, data: rows, columns });

  if (!rows.length) {
    return (
      <div className="grid min-h-52 place-items-center px-6 text-center">
        <div>
          <ShieldCheck className="mx-auto mb-3 size-6 text-slate-600" />
          <p className="text-sm font-medium text-slate-300">
            No action events yet
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Verified decisions will appear here when agents submit proposals.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] border-collapse text-left">
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id} className="border-b border-white/[0.06]">
              {group.headers.map((header) => (
                <th
                  key={header.id}
                  className="px-5 py-3 text-[9px] font-semibold tracking-[0.14em] text-slate-500"
                >
                  {header.isPlaceholder ? null : (
                    <table.FlexRender header={header} />
                  )}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => (
            <tr
              key={row.id}
              className="group border-b border-white/[0.045] last:border-0 hover:bg-white/[0.018]"
            >
              {row.getVisibleCells().map((cell, index) => (
                <td
                  key={cell.id}
                  className={`px-5 py-4 align-middle ${index === 0 ? "w-[33%]" : ""}`}
                >
                  <table.FlexRender cell={cell} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="flex items-center justify-between px-5 py-3 text-[10px] text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <Clock3 className="size-3" /> Most recent persisted events
        </span>
        <span className="inline-flex items-center gap-1">
          {rows.length} entries <ArrowUpRight className="size-3" />
        </span>
      </div>
    </div>
  );
}
