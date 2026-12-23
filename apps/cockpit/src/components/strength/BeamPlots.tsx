"use client";

import { ToolboxComponent } from "echarts/components";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { type BeamResult } from "@/lib/api/analysis";

echarts.use([ToolboxComponent]);

/** Values straight from the solver; the bend is not exaggerated. */
export function BeamPlots({ data }: { data: BeamResult }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const left = { color: t.muted, fontSize: 12, align: "left", padding: [0, 0, 0, -32] };
    const axis = {
      type: "value",
      ...chartAxis(t),
      min: 0,
      max: data.x_mm.at(-1),
      name: "Distance from the fixed end, mm",
      nameLocation: "middle",
      nameGap: 26,
    };
    return {
      animation: false,
      tooltip: { ...chartTooltip(t), trigger: "axis", axisPointer: { type: "cross" } },
      axisPointer: { link: [{ xAxisIndex: "all" }] },
      toolbox: { feature: { saveAsImage: { type: "png", name: "beam-deflection-stress" } } },
      grid: [
        { left: 40, right: 12, top: 28, height: "32%" },
        { left: 40, right: 12, top: "57%", height: "30%" },
      ],
      xAxis: [
        { ...axis, gridIndex: 0, name: "" },
        { ...axis, gridIndex: 1 },
      ],
      yAxis: [
        { type: "value", ...chartAxis(t), gridIndex: 0, name: "Bend, mm", nameTextStyle: left },
        {
          type: "value",
          ...chartAxis(t),
          gridIndex: 1,
          name: "Stress, MPa",
          nameTextStyle: left,
          min: 0,
        },
      ],
      series: [
        {
          name: "Bend, mm",
          type: "line",
          showSymbol: false,
          data: data.x_mm.map((x, i) => [x, data.deflection_mm[i]]),
          lineStyle: { color: t.brand, width: 2 },
          itemStyle: { color: t.brand },
        },
        {
          name: "Stress, MPa",
          type: "line",
          showSymbol: false,
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: data.x_mm.map((x, i) => [x, data.stress_mpa[i]]),
          lineStyle: { color: t.brand, width: 2 },
          itemStyle: { color: t.brand },
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: t.risk, type: "dashed" },
            label: { formatter: "gives way here", position: "insideEndTop", color: t.muted },
            data: [{ yAxis: data.strength_mpa }],
          },
        },
      ],
    };
  }, [data]);
  return (
    <div
      ref={host}
      className="h-80 w-full"
      role="img"
      aria-label="How far the part bends and how hard it is stressed along its length"
    />
  );
}
