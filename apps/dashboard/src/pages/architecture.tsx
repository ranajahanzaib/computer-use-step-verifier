import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import {
  Cpu,
  GitBranch,
  LockKeyhole,
  MonitorDown,
  ShieldCheck,
} from "lucide-react";
import { useMemo } from "react";

import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const nodeContent = [
  {
    id: "agent",
    label: "Computer-use agent",
    description: "Submits a typed proposal",
    icon: Cpu,
    x: 20,
    y: 220,
    accent: "blue",
  },
  {
    id: "gateway",
    label: "Local gateway",
    description: "Loopback API · fresh evidence",
    icon: MonitorDown,
    x: 260,
    y: 220,
    accent: "mint",
  },
  {
    id: "grounding",
    label: "Grounding checks",
    description: "Rust geometry · target · window",
    icon: GitBranch,
    x: 500,
    y: 70,
    accent: "blue",
  },
  {
    id: "policy",
    label: "Policy engine",
    description: "Goal bounds · deny precedence",
    icon: LockKeyhole,
    x: 500,
    y: 370,
    accent: "amber",
  },
  {
    id: "decision",
    label: "Decision",
    description: "ALLOW · REAIM · ESCALATE",
    icon: ShieldCheck,
    x: 750,
    y: 220,
    accent: "mint",
  },
];

export function ArchitecturePage() {
  const nodes = useMemo<Node[]>(
    () =>
      nodeContent.map((node) => ({
        id: node.id,
        position: { x: node.x, y: node.y },
        data: { label: <NodeCard node={node} /> },
        style: {
          width: 220,
          border: "none",
          padding: 0,
          background: "transparent",
        },
        draggable: false,
      })),
    [],
  );
  const edges = useMemo<Edge[]>(
    () => [
      {
        id: "agent-gateway",
        source: "agent",
        target: "gateway",
        animated: true,
        label: "action intent",
      },
      {
        id: "gateway-grounding",
        source: "gateway",
        target: "grounding",
        label: "observation",
      },
      {
        id: "gateway-policy",
        source: "gateway",
        target: "policy",
        label: "constraints",
      },
      {
        id: "grounding-decision",
        source: "grounding",
        target: "decision",
        label: "evidence",
      },
      {
        id: "policy-decision",
        source: "policy",
        target: "decision",
        label: "rules",
      },
    ],
    [],
  );

  return (
    <div className="mx-auto w-full max-w-[1500px]">
      <PageHeader
        eyebrow="System map"
        title="Architecture"
        description="The local gateway combines deterministic grounding checks with operator-authorized goals and policy."
      />
      <Card className="overflow-hidden">
        <CardHeader>
          <div>
            <CardTitle>Local verification path</CardTitle>
            <p className="mt-1 text-xs text-slate-500">
              Pan and zoom the diagram; use the text outline below as an
              alternative.
            </p>
          </div>
          <span className="mono text-[10px] uppercase tracking-widest text-emerald-200">
            LOCAL-FIRST
          </span>
        </CardHeader>
        <CardContent className="p-0">
          <div className="grid-bg h-[520px] w-full sm:h-[620px]">
            <ReactFlow
              nodes={nodes}
              edges={edges}
              fitView
              fitViewOptions={{ padding: 0.24 }}
              nodesDraggable={false}
              nodesConnectable={false}
              elementsSelectable={false}
              proOptions={{ hideAttribution: true }}
              defaultEdgeOptions={{
                type: "smoothstep",
                style: { stroke: "#38506b", strokeWidth: 1.5 },
                labelStyle: { fill: "#8193aa", fontSize: 10 },
                labelBgStyle: { fill: "#101722" },
                labelBgPadding: [6, 4],
                labelBgBorderRadius: 4,
              }}
            >
              <Background color="#273448" gap={22} size={1} />
              <Controls showInteractive={false} />
              <MiniMap
                pannable
                zoomable
                nodeColor={(node) =>
                  node.id === "policy"
                    ? "#c69749"
                    : node.id === "gateway" || node.id === "decision"
                      ? "#47cfa5"
                      : "#6494e0"
                }
              />
            </ReactFlow>
          </div>
        </CardContent>
      </Card>
      <section
        aria-label="Architecture stages"
        className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5"
      >
        {nodeContent.map((node, index) => {
          const Icon = node.icon;
          return (
            <Card key={node.id} className="p-4">
              <div className="flex items-center gap-2 text-slate-300">
                <span className="mono text-[10px] text-slate-600">
                  0{index + 1}
                </span>
                <Icon className="size-4 text-emerald-200" />
                <h3 className="text-xs font-medium">{node.label}</h3>
              </div>
              <p className="mt-2 text-[11px] leading-5 text-slate-500">
                {node.description}
              </p>
            </Card>
          );
        })}
      </section>
      <p className="mt-4 rounded-xl border border-amber-200/10 bg-amber-200/[0.04] px-4 py-3 text-xs leading-5 text-amber-100/75">
        The current gateway issues and consumes permits but has no desktop
        actuator. An `ALLOW` response is not evidence that an action executed.
      </p>
    </div>
  );
}

function NodeCard({ node }: { node: (typeof nodeContent)[number] }) {
  const Icon = node.icon;
  const accent =
    node.accent === "mint"
      ? "text-emerald-200 bg-emerald-300/10 border-emerald-300/15"
      : node.accent === "amber"
        ? "text-amber-200 bg-amber-300/10 border-amber-300/15"
        : "text-blue-200 bg-blue-300/10 border-blue-300/15";
  return (
    <div className="rounded-xl border border-white/10 bg-[#111925] p-4 shadow-[0_12px_38px_#0007]">
      <span
        className={`mb-3 grid size-8 place-items-center rounded-lg border ${accent}`}
      >
        <Icon className="size-4" />
      </span>
      <p className="text-xs font-semibold text-slate-100">{node.label}</p>
      <p className="mt-1 text-[10px] leading-4 text-slate-500">
        {node.description}
      </p>
    </div>
  );
}
