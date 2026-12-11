import ReactECharts from "echarts-for-react/lib/core";
import { BarChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";

echarts.use([
  BarChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
]);

export interface DecisionChartData {
  labels: string[];
  allow: number[];
  reaim: number[];
  escalate: number[];
}

export function DecisionChart({ chart }: { chart: DecisionChartData }) {
  const option = {
    animationDuration: 450,
    color: ["#5de4b8", "#76a9ff", "#ffc66e"],
    grid: { left: 8, right: 14, top: 20, bottom: 14, containLabel: true },
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" as const },
      backgroundColor: "#111925",
      borderColor: "#29364a",
      textStyle: { color: "#e8eef7" },
    },
    legend: {
      top: 0,
      right: 4,
      textStyle: { color: "#8292a8", fontSize: 10 },
      itemWidth: 7,
      itemHeight: 7,
    },
    xAxis: {
      type: "category" as const,
      data: chart.labels,
      boundaryGap: true,
      axisLine: { lineStyle: { color: "#273346" } },
      axisLabel: { color: "#77869a", fontSize: 10 },
      axisTick: { show: false },
    },
    yAxis: {
      type: "value" as const,
      minInterval: 1,
      splitLine: { lineStyle: { color: "#202a39", type: "dashed" } },
      axisLabel: { color: "#77869a", fontSize: 10 },
    },
    series: [
      {
        name: "Allow",
        type: "bar" as const,
        barMaxWidth: 28,
        data: chart.allow,
      },
      {
        name: "Re-aim",
        type: "bar" as const,
        barMaxWidth: 28,
        data: chart.reaim,
      },
      {
        name: "Escalate",
        type: "bar" as const,
        barMaxWidth: 28,
        data: chart.escalate,
      },
    ],
  };
  return (
    <ReactECharts
      echarts={echarts}
      option={option}
      notMerge
      lazyUpdate
      style={{ height: 255, width: "100%" }}
    />
  );
}
