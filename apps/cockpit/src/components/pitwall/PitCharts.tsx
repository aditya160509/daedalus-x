"use client";

import { HeatmapChart, ScatterChart } from "echarts/charts";
import { VisualMapComponent } from "echarts/components";
import { useState } from "react";
import { SegmentedControl } from "@/components/ui/primitives";
import { useQuery } from "@tanstack/react-query";
import { Stat, StatRow } from "@/components/ui/stat";
import { unitLabel, variableName } from "@/lib/names";
import { getOraclePareto, type OracleState } from "@/lib/api/oracle";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";

echarts.use([HeatmapChart, ScatterChart, VisualMapComponent]);

/** Aero map: GP-predicted CdA over the first two variables, tested runs and the next-best star. */
export function AeroMap({ s }: { s: OracleState }) {
  const [metric, setMetric] = useState<"mean" | "sd">("mean");
  const values = metric === "sd" && s.aero_map.cda_sd_m2 ? s.aero_map.cda_sd_m2 : s.aero_map.cda_m2;
  const host = useECharts(() => {
    const t = chartTheme();
    const [vx, vy] = s.variables;
    const n = s.aero_map.axis.length;
    const flat = values.flatMap((row, i) => row.map((v, j) => [i, j, v * 1e4]));
    const vals = flat.map((d) => d[2]);
    const toIdx = (u: number) => u * (n - 1);
    const lbl = (v: { low: number; high: number }, i: number) =>
      (v.low + (i / (n - 1)) * (v.high - v.low)).toFixed(1);
    return {
      animation: false,
      textStyle: { fontFamily: t.mono, color: t.muted },
      grid: { left: 44, right: 74, top: 30, bottom: 40 },
      toolbox: { feature: { saveAsImage: { type: "png", name: "drag-map" } } },
      tooltip: {
        ...chartTooltip(t),
        formatter: (p: { value: number[]; seriesIndex: number }) =>
          p.seriesIndex === 0
            ? `${metric === "sd" ? "Uncertainty" : "Drag area"} ${p.value[2].toFixed(2)} cm²`
            : p.seriesIndex === 1
              ? "Result so far"
              : "Next test",
      },
      xAxis: {
        type: "category",
        ...chartAxis(t),
        data: s.aero_map.axis.map((_, i) => lbl(vx, i)),
        name: `${variableName(vx.name)}, ${unitLabel(vx.unit)}`,
        nameLocation: "middle",
        nameGap: 24,
        splitLine: { show: false },
        axisLabel: { color: t.muted, interval: 6, fontSize: 12 },
      },
      yAxis: {
        type: "category",
        ...chartAxis(t),
        data: s.aero_map.axis.map((_, i) => lbl(vy, i)),
        name: variableName(vy.name),
        nameTextStyle: { color: t.muted, fontSize: 12, align: "left", padding: [0, 0, 0, -34] },
        splitLine: { show: false },
        axisLabel: { color: t.muted, interval: 6, fontSize: 12 },
      },
      visualMap: {
        min: Math.min(...vals),
        max: Math.max(...vals),
        right: 0,
        top: "center",
        itemHeight: 120,
        calculable: false,
        text: ["cm²", ""],
        textStyle: { color: t.muted, fontSize: 12 },
        inRange: { color: ["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"] },
        seriesIndex: 0,
      },
      series: [
        { type: "heatmap", data: flat, progressive: 0 },
        {
          type: "scatter",
          symbolSize: 7,
          itemStyle: { color: "#fff", borderColor: "#000" },
          data: s.observations.map((o) => [toIdx(o.unit[0]), toIdx(o.unit[1])]),
          coordinateSystem: "cartesian2d",
          xAxisIndex: 0,
          yAxisIndex: 0,
        },
        {
          type: "scatter",
          symbol: "path://M50 0L61 35H98L68 57L79 92L50 70L21 92L32 57L2 35H39Z",
          symbolSize: 18,
          itemStyle: { color: "#fff", borderColor: "#000", borderWidth: 1 },
          data: [[toIdx(s.next.unit[0]), toIdx(s.next.unit[1])]],
        },
      ],
    };
  }, [s, values, metric]);
  return (
    <div className="flex h-full min-h-80 flex-col gap-2">
      {s.aero_map.cda_sd_m2 && (
        <SegmentedControl
          label="Map shows"
          options={[
            { value: "mean", label: "Drag area" },
            { value: "sd", label: "Uncertainty" },
          ]}
          value={metric}
          onChange={setMetric}
        />
      )}
      <div
        ref={host}
        className="min-h-56 flex-1"
        role="img"
        aria-label={`${metric === "sd" ? "Uncertainty of the drag prediction" : "Predicted drag area"} by front wing angle and body taper`}
      />
    </div>
  );
}

/** pymoo NSGA-II front: predicted CdA against GP uncertainty; hover shows the design. */
export function ParetoFront() {
  const q = useQuery({ queryKey: ["oracle-pareto"], queryFn: getOraclePareto, staleTime: 60_000 });
  const pts = q.data?.points ?? [];
  const robust = q.data?.robust_index ?? -1;
  const pick = pts[robust];
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 48, right: 24, top: 34, bottom: 44 },
      toolbox: { feature: { saveAsImage: { type: "png", name: "pareto" } } },
      tooltip: {
        ...chartTooltip(t),
        trigger: "item",
        formatter: (p: { dataIndex: number }) => {
          const d = pts[p.dataIndex];
          return [
            `Drag area ${(d.cda_m2 * 1e4).toFixed(2)} ± ${(d.cda_sd_m2 * 1e4).toFixed(2)} cm²`,
            `Race ${d.race_p50_s.toFixed(3)} s, 9 in 10 under ${d.race_p90_s.toFixed(3)} s`,
            `Mass about ${d.mass_g.toFixed(1)} g (foam density assumed)`,
            `Rear wing chord ${d.rule_margin_mm.toFixed(1)} mm inside the rule`,
            ...Object.entries(d.params).map(([k, v]) => `${variableName(k)} ${v.toFixed(1)}`),
          ].join("<br/>");
        },
      },
      xAxis: {
        type: "value",
        name: "Predicted drag area, cm²",
        nameLocation: "middle",
        nameGap: 26,
        scale: true,
        ...chartAxis(t),
      },
      yAxis: {
        type: "value",
        name: "Uncertainty, ± cm²",
        scale: true,
        ...chartAxis(t),
      },
      series: [
        {
          type: "line",
          step: "end",
          symbol: "circle",
          symbolSize: 7,
          lineStyle: { color: t.lineStrong, width: 1 },
          itemStyle: { color: t.brand },
          data: pts.map((d, i) => ({
            value: [d.cda_m2 * 1e4, d.cda_sd_m2 * 1e4],
            symbolSize: i === robust ? 14 : 7,
            itemStyle:
              i === robust ? { color: t.ok, borderColor: t.text, borderWidth: 1 } : undefined,
          })),
        },
      ],
    };
  }, [pts, robust]);
  if (q.error) return <p className="p-4 text-sm text-destructive">{q.error.message}</p>;
  return (
    <div className="flex h-full flex-col gap-5">
      {pick && (
        <StatRow>
          <Stat
            size="sm"
            label="Best in 9 runs out of 10"
            value={pick.race_p90_s.toFixed(3)}
            unit="s"
            hint={`Typical run ${pick.race_p50_s.toFixed(3)} s`}
          />
          <Stat size="sm" label="Mass, density assumed" value={pick.mass_g.toFixed(1)} unit="g" />
          <Stat size="sm" label="Rule margin" value={pick.rule_margin_mm.toFixed(1)} unit="mm" />
          {Object.entries(pick.params).map(([k, v]) => (
            <Stat
              key={k}
              size="sm"
              label={variableName(k)}
              value={v.toFixed(k === "body_taper" ? 2 : 1)}
            />
          ))}
        </StatRow>
      )}
      <div
        ref={host}
        className="min-h-64 w-full flex-1"
        role="img"
        aria-label="Predicted drag area against its uncertainty for the best designs"
      />
    </div>
  );
}
