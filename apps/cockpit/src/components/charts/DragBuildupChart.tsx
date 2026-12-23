"use client";

import { type DragBuildup } from "@/lib/api/viz";
import { SERIES_CYCLE } from "@/lib/colormap";
import { partName } from "@/lib/names";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "./useECharts";

type Available = Extract<DragBuildup, { wall_shear: "available" }>;

function pointerX(params: unknown): number | null {
  if (typeof params !== "object" || params === null || !("axesInfo" in params)) return null;
  const axes = params.axesInfo;
  if (!Array.isArray(axes) || axes.length === 0) return null;
  const first: unknown = axes[0];
  if (typeof first !== "object" || first === null || !("value" in first)) return null;
  const value = first.value;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/**
 * Stacked-area drag build-up over x. Hovering the plot moves the linked 3D marker plane;
 * the marker is cleared on leave so a stale plane is never implied.
 */
export function DragBuildupChart({
  data,
  onMarker,
  caption,
}: {
  data: Available;
  onMarker: (x: number | null) => void;
  caption?: string;
}) {
  const host = useECharts(
    () => {
      const t = chartTheme();
      const groups = Object.entries(data.groups);
      const mm = data.x_m.map((x) => x * 1000);
      return {
        animation: false,
        textStyle: { fontFamily: t.mono },
        // The legend has its own row, clear of the axis name.
        grid: { left: 44, right: 12, top: 52, bottom: 38 },
        toolbox: {
          feature: { saveAsImage: { type: "png", name: "drag-buildup" } },
        },
        legend: {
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
          axisPointer: { type: "line", lineStyle: { color: t.lineStrong, width: 1 } },
          valueFormatter: (v: unknown) =>
            typeof v === "number" ? v.toFixed(3) : typeof v === "string" ? v : "",
        },
        xAxis: {
          type: "value",
          ...chartAxis(t),
          max: mm.at(-1),
          axisLabel: { color: t.muted, fontSize: 12, showMaxLabel: false },
          name: "Distance from the nose, mm",
          nameLocation: "middle",
          nameGap: 22,
          splitLine: { show: false },
        },
        yAxis: {
          type: "value",
          ...chartAxis(t),
          name: "Drag so far, Cd",
          nameTextStyle: { color: t.muted, fontSize: 12, align: "left", padding: [0, 0, 0, -36] },
        },
        series: groups.map(([name, values], index) => ({
          name: partName(name),
          type: "line",
          stack: "cd",
          stackStrategy: "all",
          symbol: "none",
          smooth: false,
          lineStyle: { width: 1, color: SERIES_CYCLE[index % SERIES_CYCLE.length] },
          itemStyle: { color: SERIES_CYCLE[index % SERIES_CYCLE.length] },
          areaStyle: { opacity: 0.34 },
          // The server already adds these up from the nose; summing again gave a Cd near 40.
          data: values.map((value, i) => [mm[i], value]),
        })),
      };
    },
    [data],
    {
      updateAxisPointer: (params) => {
        const x = pointerX(params);
        if (x !== null) onMarker(x / 1000);
      },
      globalout: () => onMarker(null),
    },
  );
  return (
    <figure className="flex h-full min-h-0 min-w-0 flex-col p-4 pt-2">
      <div
        ref={host}
        className="min-h-0 w-full flex-1"
        role="img"
        aria-label="Cumulative drag build-up along the car, stacked by component group"
      />
      {caption && (
        <figcaption className="pt-2 text-xs leading-relaxed text-muted-foreground">
          {caption}
        </figcaption>
      )}
    </figure>
  );
}
