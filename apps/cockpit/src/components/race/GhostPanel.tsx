"use client";

import { GitDiff as GitCompareArrows } from "@phosphor-icons/react";
import { chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { EmptyState, Panel } from "@/components/ui/primitives";
import { Field } from "@/components/ui/field";
import { Stat } from "@/components/ui/stat";
import { Slider } from "@/components/ui/slider";
import type { DeltaPoint } from "./raceMath";
import type { RacePreset } from "./presets";

const MANUAL = "manual";

/**
 * Ghost race: a second configuration on the far lane. Either a saved what-if preset or just
 * another CdA; both cars use the primary run's thrust and track, so the comparison is honest.
 */
export function GhostPanel({
  presets,
  selectedId,
  onSelect,
  manualCdaCm2,
  onManualCda,
  gapMs,
  gapNote,
  curve,
  busy,
  geometry,
}: {
  presets: RacePreset[];
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  manualCdaCm2: number;
  onManualCda: (value: number) => void;
  gapMs: number | null;
  gapNote: string;
  curve: DeltaPoint[];
  busy: boolean;
  /** Picker for the car shape shown beside yours; it does not change the motion. */
  geometry?: React.ReactNode;
}) {
  const value = selectedId ?? MANUAL;

  const host = useECharts(() => {
    const t = chartTheme();
    const xs = curve.map((p) => p.x);
    return {
      animation: false,
      textStyle: { fontFamily: t.mono },
      grid: { left: 46, right: 14, top: 16, bottom: 28 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: unknown) =>
          typeof v === "number" ? `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(0)} ms` : "DNF",
      },
      xAxis: {
        type: "value",
        min: xs[0] ?? 0,
        max: xs.at(-1) ?? 1,
        name: "Distance, m",
        nameLocation: "middle",
        nameGap: 20,
        nameTextStyle: { color: t.muted, fontSize: 12 },
        axisLine: { lineStyle: { color: t.line } },
        splitLine: { show: false },
        axisLabel: { color: t.muted, fontSize: 12 },
      },
      yAxis: {
        type: "value",
        name: "Gap, ms",
        nameLocation: "middle",
        nameGap: 34,
        nameTextStyle: { color: t.muted, fontSize: 12 },
        splitNumber: 3,
        axisLine: { show: false },
        splitLine: { lineStyle: { color: t.line, opacity: 0.6 } },
        axisLabel: { color: t.muted, fontSize: 12, formatter: (v: number) => v.toFixed(0) },
      },
      series: [
        {
          type: "line",
          showSymbol: false,
          connectNulls: false,
          lineStyle: { width: 1.5, color: t.brand },
          itemStyle: { color: t.brand },
          areaStyle: { color: t.brand, opacity: 0.08 },
          data: curve.map((p) => [p.x, p.dt === null ? null : p.dt * 1000]),
          markLine:
            gapMs === null
              ? undefined
              : {
                  silent: true,
                  symbol: "none",
                  lineStyle: { color: t.text2, type: "dashed", width: 1 },
                  label: { color: t.text2, fontSize: 12, show: false, formatter: "" },
                  data: [{ xAxis: xs.at(-1) ?? 0 }],
                },
        },
      ],
    };
  }, [curve, gapMs]);

  return (
    <Panel
      title="Race against another setup"
      description="A second car in the next lane with the same thrust and track. The curve shows where along the track the gap opens."
      actions={geometry}
      bodyClassName="flex min-h-0 flex-col gap-5 p-4 pt-3"
    >
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
        <Stat
          size="lg"
          label={
            gapMs === null ? "Finish gap" : gapMs < 0 ? "The other car wins by" : "Our car wins by"
          }
          value={gapMs === null ? "—" : Math.abs(gapMs).toFixed(0)}
          unit={gapMs === null ? undefined : "ms"}
          hint={gapMs === null ? gapNote : undefined}
        />
        <Field label="Against" className="w-52">
          <select
            aria-label="Setup to race against"
            value={value}
            onChange={(event) =>
              onSelect(event.target.value === MANUAL ? null : event.target.value)
            }
            className="h-8 min-w-0 px-2.5 text-sm"
          >
            <option value={MANUAL}>Same car, other drag</option>
            {presets.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </Field>
      </div>
      {selectedId === null && (
        <div>
          <div className="flex justify-between text-xs text-text-2">
            <span>Its drag area</span>
            <span className="text-foreground">{manualCdaCm2.toFixed(1)} cm²</span>
          </div>
          <Slider
            aria-label="Drag area of the other car, cm²"
            min={0}
            max={60}
            step={0.5}
            value={[manualCdaCm2]}
            onValueChange={(next: number[]) => {
              const v = next[0];
              if (v !== undefined) onManualCda(v);
            }}
            className="px-0.5"
          />
        </div>
      )}
      <div className="relative min-h-36 w-full flex-1">
        <div
          ref={host}
          className="h-full w-full"
          role="img"
          aria-label="Time gap between the two cars along the track"
        />
        {curve.length === 0 && (
          <div className="absolute inset-0">
            <EmptyState
              icon={<GitCompareArrows size={18} />}
              title={busy ? "Racing both cars…" : "Nothing to compare yet"}
            >
              Both cars have to finish. Try a lower drag area.
            </EmptyState>
          </div>
        )}
      </div>
    </Panel>
  );
}
