"use client";

import { ToolboxComponent } from "echarts/components";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { Stat, StatRow } from "@/components/ui/stat";
import { Button } from "@/components/ui/button";
import { reactionStats, RETAINED_ATTEMPTS, type ReactionAttempt } from "@/lib/reactionHistory";

echarts.use([ToolboxComponent]);
const display = (v: number | null) => (v === null ? "—" : v.toFixed(0));

export function ReactionHistory({ attempts }: { attempts: ReactionAttempt[] }) {
  const stats = reactionStats(attempts);
  const recent = attempts.slice(-50);
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 40, right: 8, top: 30, bottom: 24 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: unknown) => (v == null ? "False start" : `${Number(v).toFixed(0)} ms`),
      },
      toolbox: { feature: { saveAsImage: { type: "png", name: "browser-reaction-practice" } } },
      xAxis: {
        type: "category",
        ...chartAxis(t),
        data: recent.map(
          (a, i) =>
            `${attempts.length - recent.length + i + 1}${a.outcome === "false_start" ? " ×" : ""}`,
        ),
        name: "",
      },
      yAxis: { type: "value", ...chartAxis(t), name: "Reaction, ms", min: 0 },
      series: [
        {
          type: "line",
          name: "Reaction",
          connectNulls: false,
          symbolSize: 5,
          lineStyle: { color: t.brand, width: 1 },
          itemStyle: { color: t.brand },
          data: recent.map((a) => a.ms),
        },
      ],
    };
  }, [attempts]);
  const exportHistory = () => {
    const url = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            {
              provenance: "browser_practice",
              retained_limit: RETAINED_ATTEMPTS,
              attempts,
              statistics: stats,
              caveat:
                "Display/input latency included; not track timing or independently validated measurement.",
            },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      ),
    );
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "reaction-practice.json";
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  if (!attempts.length) {
    return (
      <p className="text-xs text-muted-foreground">
        Press the lights to try. Results collect here.
      </p>
    );
  }
  return (
    <section className="space-y-4" aria-label="Practice results">
      <StatRow>
        <Stat size="sm" label="Middle result" value={display(stats.median)} unit="ms" />
        <Stat
          size="sm"
          label="8 in 10 between"
          value={`${display(stats.p10)}–${display(stats.p90)}`}
          unit="ms"
        />
        <Stat
          size="sm"
          label="False starts"
          value={`${stats.falseStarts} of ${stats.recordedAttempts}`}
        />
      </StatRow>
      <div
        ref={host}
        className="h-40 w-full"
        role="img"
        aria-label="Last 50 practice attempts; crosses and gaps mark false starts"
      />
      <div className="flex items-center justify-between gap-4">
        <p className="text-xs text-text-3">
          Practice only. The screen and keyboard add delay, so do not use this as a race-day time.
        </p>
        <Button size="sm" variant="secondary" onClick={exportHistory}>
          Export
        </Button>
      </div>
    </section>
  );
}
