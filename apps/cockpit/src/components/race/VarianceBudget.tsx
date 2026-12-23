"use client";

import { useState } from "react";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Input } from "@/components/ui/input";
import { Stat } from "@/components/ui/stat";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";

const SOURCES = [
  { name: "Drag area", unit: "cm²", hint: "How well airflow runs know the drag" },
  { name: "Driver reaction", unit: "ms", hint: "How much starts vary" },
  { name: "Timing gate", unit: "ms", hint: "How precise the gate is" },
];

function VarianceChart({ shares }: { shares: number[] }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 104, right: 16, top: 4, bottom: 40 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: number) => `${v.toFixed(0)}% of the doubt`,
      },
      xAxis: {
        ...chartAxis(t),
        type: "value",
        name: "Share of the doubt, %",
        nameLocation: "middle",
        nameGap: 27,
      },
      yAxis: { ...chartAxis(t), type: "category", inverse: true, data: SOURCES.map((s) => s.name) },
      series: [{ type: "bar", data: shares, barMaxWidth: 12, itemStyle: { color: t.brand } }],
    };
  }, [shares]);
  return (
    <div
      ref={host}
      className="h-40 w-full"
      role="img"
      aria-label="Share of the doubt from drag, reaction and timing"
    />
  );
}

export function VarianceBudget({ msPerCm2 }: { msPerCm2: number }) {
  const [inputs, setInputs] = useState(["", "", ""]);
  const ready = inputs.every(
    (v) => v.trim() !== "" && Number.isFinite(Number(v)) && Number(v) >= 0 && Number(v) <= 1000,
  );
  const values = inputs.map((v, i) => (Number(v) * (i === 0 ? msPerCm2 : 1)) ** 2);
  const variance = values.reduce((a, b) => a + b, 0);
  const total = Math.sqrt(variance);
  return (
    <Panel
      title="How sure is one race time?"
      description="Adds three independent sources of doubt. Enter one standard deviation for each; use 0 to leave one out."
      actions={<ProvenanceBadge value="estimated" />}
      bodyClassName="space-y-6 p-4 pt-3"
    >
      <div className="grid gap-4 sm:grid-cols-3">
        {SOURCES.map((source, i) => (
          <label
            key={source.name}
            htmlFor={`variance-source-${i}`}
            className="grid content-start gap-1.5 text-xs text-text-2"
          >
            {source.name}, ± {source.unit}
            <Input
              id={`variance-source-${i}`}
              type="number"
              min={0}
              max={1000}
              step="any"
              value={inputs[i]}
              onChange={(event) =>
                setInputs(inputs.map((v, j) => (i === j ? event.target.value : v)))
              }
            />
            <span className="text-text-3">{source.hint}</span>
          </label>
        ))}
      </div>
      {ready ? (
        <>
          <Stat
            size="lg"
            label="All together, one standard deviation"
            value={`± ${total.toFixed(0)}`}
            unit="ms"
          />
          {variance > 0 && <VarianceChart shares={values.map((v) => (100 * v) / variance)} />}
        </>
      ) : (
        <p className="text-xs text-muted-foreground">Fill in all three to see the total.</p>
      )}
    </Panel>
  );
}
