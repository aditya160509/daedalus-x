"use client";

import { useState } from "react";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Input } from "@/components/ui/input";
import { Panel } from "@/components/ui/primitives";
import { Stat } from "@/components/ui/stat";

function DeflectionBars({ predicted, measured }: { predicted: number; measured: number }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 72, right: 12, top: 4, bottom: 40 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: number) => `${v.toFixed(2)} mm`,
      },
      xAxis: {
        ...chartAxis(t),
        type: "value",
        name: "Bend at the tip, mm",
        nameLocation: "middle",
        nameGap: 27,
      },
      yAxis: { ...chartAxis(t), type: "category", inverse: true, data: ["Predicted", "Measured"] },
      series: [
        {
          type: "bar",
          barMaxWidth: 14,
          data: [
            { value: predicted, itemStyle: { color: t.brand } },
            { value: measured, itemStyle: { color: t.ok } },
          ],
        },
      ],
    };
  }, [predicted, measured]);
  return (
    <div
      ref={host}
      className="h-36 w-full"
      role="img"
      aria-label="Predicted and measured tip deflection at the same load"
    />
  );
}

export function LoadComparison({ force, predicted }: { force: string; predicted: number }) {
  const [reading, setReading] = useState("");
  const [sameSetup, setSameSetup] = useState(false);
  const measured = Number(reading);
  const ready = sameSetup && reading.trim() !== "" && Number.isFinite(measured) && measured >= 0;
  return (
    <Panel
      title="What did the real test say?"
      description={`Hang ${force} on the real part, held the same way, and measure how far the tip moves. This stays on this page.`}
      bodyClassName="space-y-5 p-4 pt-3"
    >
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <label htmlFor="beam-measured-deflection" className="grid w-40 gap-1.5 text-xs text-text-2">
          Measured bend, mm
          <Input
            id="beam-measured-deflection"
            type="number"
            min={0}
            step="any"
            value={reading}
            onChange={(e) => setReading(e.target.value)}
          />
        </label>
        <label className="flex h-8 items-center gap-2 text-xs text-text-2">
          <input
            type="checkbox"
            checked={sameSetup}
            onChange={(e) => setSameSetup(e.target.checked)}
          />
          Same load and same grip as above
        </label>
      </div>
      {ready && (
        <>
          <Stat
            label={
              measured > predicted ? "The real part bends more, by" : "The real part bends less, by"
            }
            value={Math.abs(measured - predicted).toFixed(2)}
            unit="mm"
          />
          <DeflectionBars predicted={predicted} measured={measured} />
        </>
      )}
    </Panel>
  );
}
