"use client";

import { useState } from "react";
import { ToolboxComponent } from "echarts/components";
import { SegmentedControl } from "@/components/ui/primitives";
import { forceWaterfall } from "@/lib/forceWaterfall";
import { partName } from "@/lib/names";
import { SERIES } from "@/lib/colormap";
import { chartAxis, chartTheme, chartTooltip, echarts, useECharts } from "./useECharts";

echarts.use([ToolboxComponent]);

export interface ComponentForce {
  name: string;
  pressure: number;
  viscous: number;
}

/** Signed per-component drag split into pressure and viscous parts (spec §4.4a). */
export function ForceBars({ data, unit }: { data: ComponentForce[]; unit: string }) {
  const [view, setView] = useState<"split" | "waterfall">("waterfall");
  const host = useECharts(() => {
    const t = chartTheme();
    const rows = forceWaterfall(data);
    const names =
      view === "waterfall"
        ? rows.map((d) => (d.name === "Component sum" ? "Whole car" : partName(d.name)))
        : data.map((d) => partName(d.name));
    return {
      animation: false,
      textStyle: { fontFamily: t.mono },
      grid: { left: 84, right: 16, top: view === "split" ? 28 : 4, bottom: 36 },
      toolbox: { feature: { saveAsImage: { type: "png", name: "component-drag" } } },
      legend: {
        show: view === "split",
        top: 0,
        left: 0,
        icon: "roundRect",
        itemWidth: 10,
        itemHeight: 6,
        textStyle: { color: t.text2, fontSize: 12 },
      },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (v: unknown) =>
          typeof v === "number" ? `${v.toFixed(2)} ${unit}` : String(v),
      },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        name: `Drag, ${unit}`,
        nameLocation: "middle",
        nameGap: 24,
      },
      yAxis: {
        type: "category",
        ...chartAxis(t),
        data: names,
        inverse: true,
        splitLine: { show: false },
        axisLabel: { color: t.text2, fontSize: 12 },
      },
      series:
        view === "waterfall"
          ? [
              {
                name: "offset",
                type: "bar",
                stack: "waterfall",
                stackStrategy: "all",
                barWidth: 14,
                silent: true,
                itemStyle: { color: "transparent" },
                emphasis: { disabled: true },
                tooltip: { show: false },
                data: rows.map((r) => Math.min(r.start, r.end)),
              },
              {
                name: "Adds",
                type: "bar",
                stack: "waterfall",
                stackStrategy: "all",
                barWidth: 14,
                data: rows.map((r, i) => ({
                  value: Math.abs(r.delta),
                  itemStyle: {
                    color: i === rows.length - 1 ? t.text2 : r.delta < 0 ? t.muted : t.brand,
                  },
                })),
                tooltip: {
                  valueFormatter: (_v: unknown, index: number) => {
                    const row = rows[index];
                    return `${row.delta.toFixed(3)} ${unit} (pressure ${row.pressure.toFixed(3)}, friction ${row.viscous.toFixed(3)} ${unit})`;
                  },
                },
              },
            ]
          : [
              {
                name: "Pressure",
                type: "bar",
                stack: "d",
                barWidth: 14,
                itemStyle: { color: SERIES.blue, borderRadius: 2 },
                data: data.map((d) => d.pressure),
              },
              {
                name: "Skin friction",
                type: "bar",
                stack: "d",
                barWidth: 14,
                itemStyle: { color: SERIES.violet, borderRadius: 2 },
                data: data.map((d) => d.viscous),
              },
            ],
    };
  }, [data, unit, view]);
  return (
    <div className="flex h-full min-h-0 flex-col gap-3 p-4 pt-2">
      <SegmentedControl
        label="Show"
        value={view}
        onChange={setView}
        options={[
          { value: "waterfall", label: "Adding up" },
          { value: "split", label: "Pressure and friction" },
        ]}
      />
      <div
        ref={host}
        className="min-h-48 w-full flex-1"
        role="img"
        aria-label={
          view === "waterfall"
            ? "Drag of each part, adding up to the whole car"
            : "Pressure and skin friction drag of each part"
        }
      />
    </div>
  );
}
