"use client";

import { chartAxis, chartTheme, chartTooltip, useECharts } from "./useECharts";

const MARKS: Record<string, string> = { p5: "1 in 20", p50: "typical", p95: "19 in 20" };

/** Histogram of Monte Carlo race times with p5 / p50 / p95 markers. */
export function SpreadChart({
  edges,
  counts,
  percentiles,
  caption,
}: {
  edges: number[];
  counts: number[];
  percentiles: Record<string, number>;
  caption?: string;
}) {
  const host = useECharts(() => {
    const t = chartTheme();
    const centres = counts.map((_, i) => (edges[i] + edges[i + 1]) / 2);
    const width = edges.length > 1 ? edges[1] - edges[0] : 0;
    return {
      animation: false,
      textStyle: { fontFamily: t.mono },
      grid: { left: 32, right: 16, top: 28, bottom: 40 },
      toolbox: {
        feature: { saveAsImage: { type: "png", name: "race-time-spread" } },
      },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        formatter: (p: Array<{ data: [number, number] }>) => {
          const [x, c] = p[0].data;
          return `${(x - width / 2).toFixed(3)}–${(x + width / 2).toFixed(3)} s<br/>${c} runs`;
        },
      },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        min: edges[0],
        max: edges.at(-1),
        name: "Race time, s",
        nameLocation: "middle",
        nameGap: 26,
        splitLine: { show: false },
        axisLabel: {
          color: t.muted,
          fontSize: 12,
          formatter: (v: number) => v.toFixed(2),
        },
      },
      yAxis: {
        type: "value",
        ...chartAxis(t),
        splitNumber: 3,
      },
      series: [
        {
          type: "bar",
          barWidth: "92%",
          itemStyle: { color: t.brand, opacity: 0.75, borderRadius: [2, 2, 0, 0] },
          data: centres.map((x, i) => [x, counts[i]]),
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: t.text2, type: "dashed", width: 1 },
            label: {
              color: t.text2,
              fontSize: 12,
              formatter: (p: { name: string }) => MARKS[p.name] ?? p.name,
            },
            data: Object.entries(percentiles).map(([name, xAxis]) => ({ name, xAxis })),
          },
        },
      ],
    };
  }, [edges, counts, percentiles]);
  return (
    <figure className="flex h-full min-h-0 min-w-0 flex-col">
      <div
        ref={host}
        className="min-h-0 w-full flex-1"
        role="img"
        aria-label="Race time distribution"
      />
      {caption && (
        <figcaption className="pt-2 text-xs leading-relaxed text-muted-foreground">
          {caption}
        </figcaption>
      )}
    </figure>
  );
}
