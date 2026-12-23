"use client";

import { chartAxis, chartTheme, chartTooltip, useECharts } from "./useECharts";

export interface HistorySeries {
  name: string;
  values: number[];
  color: string;
}

/** Iteration history (convergence, residuals). Log axis for residuals. */
export function HistoryChart({
  iteration,
  series,
  yLabel,
  log = false,
  band,
  yRange,
  ariaLabel,
  exportName = "iteration-history",
  cursorGroup,
  caption,
}: {
  iteration: number[];
  series: HistorySeries[];
  yLabel: string;
  log?: boolean;
  /** Shaded acceptance window, e.g. the Cd stability window. */
  band?: { from: number; label: string };
  /** Fixed y extent, e.g. to hide the start-up transient; the full history stays zoomable. */
  yRange?: [number, number];
  ariaLabel: string;
  exportName?: string;
  cursorGroup?: string;
  caption?: string;
}) {
  const host = useECharts(
    () => {
      const t = chartTheme();
      return {
        animation: false,
        textStyle: { fontFamily: t.mono },
        grid: { left: 60, right: 12, top: 32, bottom: 40 },
        axisPointer: { show: true, label: { show: false } },
        dataZoom: [
          {
            type: "inside",
            filterMode: "none",
            zoomOnMouseWheel: "ctrl",
            preventDefaultMouseMove: false,
          },
        ],
        toolbox: {
          feature: { saveAsImage: { type: "png", name: exportName } },
        },
        legend: {
          top: 0,
          left: 0,
          icon: "roundRect",
          itemWidth: 10,
          itemHeight: 3,
          textStyle: { color: t.text2, fontSize: 12 },
        },
        tooltip: {
          ...chartTooltip(t),
          trigger: "axis",
          valueFormatter: (v: unknown) => (typeof v === "number" ? v.toPrecision(4) : String(v)),
        },
        xAxis: {
          type: "value",
          ...chartAxis(t),
          min: iteration[0],
          max: iteration[iteration.length - 1],
          name: "Solver step",
          nameLocation: "middle",
          nameGap: 26,
          splitLine: { show: false },
        },
        yAxis: {
          type: log ? "log" : "value",
          ...chartAxis(t),
          scale: !log,
          min: yRange?.[0],
          max: yRange?.[1],
          name: yLabel,
          nameLocation: "middle",
          nameGap: 42,
          splitNumber: 4,
          axisLabel: {
            color: t.muted,
            fontSize: 12,
            formatter: (v: number) => (log ? v.toExponential(0) : v.toPrecision(3)),
          },
        },
        series: series.map((s, i) => ({
          name: s.name,
          type: "line",
          showSymbol: false,
          sampling: "lttb",
          lineStyle: { width: 1.5, color: s.color },
          itemStyle: { color: s.color },
          data: iteration.map((x, k) => [x, s.values[k]]),
          markArea:
            i === 0 && band
              ? {
                  silent: true,
                  itemStyle: { color: "rgba(255,255,255,0.05)" },
                  label: { show: true, color: t.muted, fontSize: 12, position: "insideTop" },
                  data: [[{ xAxis: band.from, name: band.label }, { xAxis: iteration.at(-1) }]],
                }
              : undefined,
        })),
      };
    },
    [iteration, series, yLabel, log, band, yRange, exportName],
    undefined,
    cursorGroup,
  );
  return (
    <figure className="flex h-full min-h-0 min-w-0 flex-col p-4 pt-2">
      <div ref={host} className="min-h-0 w-full flex-1" role="img" aria-label={ariaLabel} />
      {caption && (
        <figcaption className="pt-2 text-xs leading-relaxed text-muted-foreground">
          {caption}
        </figcaption>
      )}
    </figure>
  );
}
