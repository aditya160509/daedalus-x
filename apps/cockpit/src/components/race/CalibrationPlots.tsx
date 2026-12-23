"use client";

import { ScatterChart } from "echarts/charts";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";

echarts.use([ScatterChart]);

function padding(low: number, high: number): number {
  const span = Math.abs(high - low);
  return span > 0 ? span * 0.08 : Math.max(Math.abs(low) * 0.05, 1e-6);
}

export interface HeldOutRow {
  measured_s: number;
  median_s: number;
  p05_s: number;
  p95_s: number;
  error_s: number;
}

/** Measured versus predicted median with the returned prediction interval and a y = x reference. */
export function HeldOutPlot({ rows, labels }: { rows: HeldOutRow[]; labels: string[] }) {
  const predictedHost = useECharts(() => {
    const t = chartTheme();
    const all = rows.flatMap((row) => [row.measured_s, row.p05_s, row.p95_s]);
    const pad = padding(Math.min(...all), Math.max(...all));
    const low = Math.min(...all) - pad;
    const high = Math.max(...all) + pad;
    return {
      animation: false,
      grid: { left: 56, right: 16, top: 16, bottom: 42 },
      toolbox: {
        feature: {
          saveAsImage: { type: "png", name: "held-out-measured-vs-predicted" },
        },
      },
      tooltip: {
        ...chartTooltip(t),
        formatter: (params: { dataIndex: number }) => {
          const row = rows[params.dataIndex];
          if (!row) return "";
          return `${labels[params.dataIndex] ?? `row ${params.dataIndex}`}<br/>Measured ${row.measured_s.toFixed(3)} s<br/>Predicted ${row.median_s.toFixed(3)} s<br/>Range ${row.p05_s.toFixed(3)}–${row.p95_s.toFixed(3)} s<br/>Miss ${(row.error_s * 1000).toFixed(1)} ms`;
        },
      },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        min: low,
        max: high,
        name: "Measured, s",
        nameLocation: "middle",
        nameGap: 26,
        axisLabel: { color: t.muted, fontSize: 12, formatter: (v: number) => v.toFixed(3) },
      },
      yAxis: {
        type: "value",
        ...chartAxis(t),
        min: low,
        max: high,
        name: "Predicted, s",
        nameLocation: "middle",
        nameGap: 42,
        axisLabel: { color: t.muted, fontSize: 12, formatter: (v: number) => v.toFixed(3) },
      },
      series: [
        {
          type: "line",
          // Null separators keep each interval vertical instead of joining different runs.
          data: rows.flatMap((row) => [
            [row.measured_s, row.p05_s],
            [row.measured_s, row.p95_s],
            null,
          ]),
          showSymbol: false,
          silent: true,
          lineStyle: { color: t.muted, width: 1, opacity: 0.7 },
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: t.muted, type: "dashed", width: 1 },
            label: { show: false },
            data: [[{ coord: [low, low] }, { coord: [high, high] }]],
          },
        },
        {
          type: "scatter",
          symbolSize: 9,
          itemStyle: { color: t.brand, borderColor: t.popover, borderWidth: 1 },
          data: rows.map((row) => [row.measured_s, row.median_s]),
        },
      ],
    };
  }, [rows, labels]);
  const residualHost = useECharts(() => {
    const t = chartTheme();
    const values = rows.map((row) => row.error_s * 1000);
    return {
      animation: false,
      grid: { left: 52, right: 12, top: 12, bottom: 48 },
      toolbox: {
        feature: { saveAsImage: { type: "png", name: "held-out-residuals" } },
      },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: unknown) => `${Number(v).toFixed(1)} ms`,
      },
      xAxis: {
        type: "category",
        ...chartAxis(t),
        data: labels,
        axisLabel: { color: t.muted, fontSize: 12, rotate: labels.length > 6 ? 35 : 0 },
        splitLine: { show: false },
      },
      yAxis: {
        type: "value",
        ...chartAxis(t),
        name: "Predicted minus measured, ms",
        axisLabel: { color: t.muted, fontSize: 12 },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 22,
          data: values.map((value) => ({
            value,
            itemStyle: { color: value > 0 ? t.risk : t.brand },
          })),
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: t.muted, width: 1 },
            label: { show: false },
            data: [{ yAxis: 0 }],
          },
        },
      ],
    };
  }, [rows, labels]);
  return (
    <div className="space-y-3">
      <div>
        <div
          ref={predictedHost}
          className="h-64 w-full"
          role="img"
          aria-label="Held-out measured time against predicted median with the returned 90 percent interval and the y equals x reference"
        />
      </div>
      <div>
        <div
          ref={residualHost}
          className="h-40 w-full"
          role="img"
          aria-label="Held-out residual per run: predicted median minus measured time"
        />
      </div>
    </div>
  );
}

export function CalibrationDensity({
  label,
  unit,
  scale,
  bins,
}: {
  label: string;
  unit: string;
  scale: number;
  bins: [number, number, number][];
}) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      toolbox: { feature: { saveAsImage: { type: "png", name: `calibration-${label}` } } },
      legend: {
        left: 0,
        top: 0,
        itemWidth: 14,
        itemHeight: 8,
        textStyle: { color: t.text2, fontSize: 12 },
      },
      grid: { left: 56, right: 12, top: 52, bottom: 42 },
      tooltip: { ...chartTooltip(t), trigger: "axis" },
      xAxis: {
        ...chartAxis(t),
        type: "value",
        scale: true,
        name: unit ? `${label}, ${unit}` : label,
        nameLocation: "middle",
        nameGap: 28,
      },
      yAxis: {
        ...chartAxis(t),
        type: "value",
        name: "How likely",
      },
      series: [
        {
          type: "line",
          name: "Starting guess",
          showSymbol: false,
          color: t.muted,
          data: bins.map(([x, prior]) => [x * scale, prior / scale]),
        },
        {
          type: "line",
          name: "After the runs",
          showSymbol: false,
          step: "middle",
          color: t.brand,
          data: bins.map(([x, , posterior]) => [x * scale, posterior / scale]),
        },
      ],
    };
  }, [label, unit, scale, bins]);
  return (
    <div
      ref={host}
      className="h-52 w-full"
      role="img"
      aria-label={`Prior versus posterior density for ${label}`}
    />
  );
}

export function PredictiveDiagnostics({
  rows,
}: {
  rows: (HeldOutRow & { predictive_rank?: number })[];
}) {
  const host = useECharts(() => {
    const t = chartTheme();
    const ranks = rows
      .flatMap((r) => (r.predictive_rank == null ? [] : [r.predictive_rank]))
      .toSorted((a, b) => a - b);
    return {
      animation: false,
      grid: [
        { left: 58, right: 25, top: 30, height: "32%" },
        { left: 58, right: 25, top: "60%", bottom: 40 },
      ],
      tooltip: { ...chartTooltip(t), trigger: "axis" },
      xAxis: [
        {
          ...chartAxis(t),
          type: "category",
          data: rows.map((_, i) => i + 1),
          name: "Run",
        },
        {
          ...chartAxis(t),
          type: "value",
          min: 0,
          max: 1,
          gridIndex: 1,
          name: "Where each time fell in its range, 0 to 1",
          nameLocation: "middle",
          nameGap: 25,
        },
      ],
      yAxis: [
        { ...chartAxis(t), type: "value", name: "Miss, ms" },
        { ...chartAxis(t), type: "value", min: 0, max: 1, gridIndex: 1, name: "Share of runs" },
      ],
      series: [
        {
          type: "line",
          data: rows.map((r) => +(r.error_s * 1000).toFixed(2)),
          itemStyle: { color: t.brand },
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { type: "dashed", color: t.muted },
            data: [{ yAxis: 0 }],
          },
        },
        {
          type: "line",
          xAxisIndex: 1,
          yAxisIndex: 1,
          showSymbol: false,
          lineStyle: { type: "dashed", color: t.muted },
          data: [
            [0, 0],
            [1, 1],
          ],
        },
        {
          type: "line",
          xAxisIndex: 1,
          yAxisIndex: 1,
          step: "end",
          showSymbol: false,
          itemStyle: { color: t.brand },
          data: ranks.length
            ? [[0, 0], ...ranks.map((rank, i) => [rank, (i + 1) / ranks.length]), [1, 1]]
            : [],
        },
      ],
    };
  }, [rows]);
  return (
    <figure className="space-y-1">
      <div
        ref={host}
        className="h-96 w-full"
        role="img"
        aria-label="Held-out residual trend and posterior predictive rank distribution"
      />
      <figcaption className="text-xs text-muted-foreground">
        Below: a well-judged range keeps the solid line near the dashed one. A few runs can wander.
      </figcaption>
    </figure>
  );
}

export function RepeatRunControl({ times }: { times: number[] }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const mean = times.reduce((sum, time) => sum + time, 0) / times.length;
    const range =
      times.slice(1).reduce((sum, time, i) => sum + Math.abs(time - times[i]), 0) /
      (times.length - 1);
    const upper = mean + (3 * range) / 1.128;
    const lower = mean - (3 * range) / 1.128;
    return {
      animation: false,
      grid: { left: 62, right: 34, top: 30, bottom: 39 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: number) => `${v.toFixed(3)} s`,
      },
      xAxis: {
        ...chartAxis(t),
        type: "category",
        name: "Run, in file order",
        nameLocation: "middle",
        nameGap: 25,
        data: times.map((_, i) => i + 1),
      },
      yAxis: {
        ...chartAxis(t),
        type: "value",
        name: "Car time, s",
        scale: true,
        min: Math.min(lower, ...times) - Math.max(range, 0.001),
        max: Math.max(upper, ...times) + Math.max(range, 0.001),
      },
      series: [
        {
          type: "line",
          data: times.map((value) => ({
            value,
            itemStyle: { color: value < lower || value > upper ? t.risk : t.brand },
          })),
          lineStyle: { color: t.brand },
          markLine: {
            symbol: "none",
            silent: true,
            lineStyle: { type: "dashed", color: t.muted },
            label: { show: false },
            data: [{ yAxis: lower }, { yAxis: mean }, { yAxis: upper }],
          },
        },
      ],
    };
  }, [times]);
  return (
    <figure className="space-y-1">
      <div
        ref={host}
        className="h-56 w-full"
        role="img"
        aria-label="Individuals control chart for ordered repeat-run timings"
      />
      <figcaption className="text-xs text-muted-foreground">
        A run outside the outer dashed lines is worth a second look: something may have changed.
      </figcaption>
    </figure>
  );
}
