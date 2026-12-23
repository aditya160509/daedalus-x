"use client";

import { ToolboxComponent } from "echarts/components";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { Notes } from "@/components/ui/fold";
import { variableName } from "@/lib/names";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { type OracleSensitivity } from "@/lib/api/oracle";

echarts.use([ToolboxComponent]);
type Diagnostics = OracleSensitivity["gp"];
type Row = Diagnostics["length_scales"][number];
const columns: DataColumn<Row>[] = [
  { accessorKey: "name", header: "Size", cell: (c) => variableName(String(c.getValue())) },
  {
    accessorKey: "normalised",
    header: "Share of range",
    meta: { numeric: true },
    cell: (c) => Number(c.getValue()).toFixed(2),
  },
  {
    accessorKey: "physical",
    header: "Distance",
    meta: { numeric: true },
    cell: (c) => `${Number(c.getValue()).toFixed(1)} ${c.row.original.unit}`,
  },
  {
    accessorKey: "at_bound",
    header: "Fit",
    cell: (c) => (c.getValue() ? "At its limit, treat with care" : "Fine"),
  },
];

export function GpParameters({ data }: { data: Diagnostics }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 0, right: 24, top: 8, bottom: 32, containLabel: true },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: unknown) => `${Number(v).toFixed(2)} of its range`,
      },
      toolbox: { feature: { saveAsImage: { type: "png", name: "oracle-gp-length-scales" } } },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        name: "Distance before drag changes, share of range",
        nameLocation: "middle",
        nameGap: 28,
        min: 0,
      },
      yAxis: {
        type: "category",
        ...chartAxis(t),
        inverse: true,
        data: data.length_scales.map((r) => variableName(r.name)),
      },
      series: [
        {
          type: "bar",
          name: "Distance",
          barMaxWidth: 14,
          itemStyle: { color: t.brand },
          data: data.length_scales.map((r) => r.normalised),
        },
      ],
    };
  }, [data]);
  return (
    <div className="space-y-4">
      {!data.fit_success && (
        <p role="alert" className="text-xs text-risk">
          The model fit did not settle: {data.fit_message}
        </p>
      )}
      <div
        ref={host}
        className="h-52 w-full"
        role="img"
        aria-label="How far each size must change before drag changes, as a share of its range"
      />
      <DataTable data={data.length_scales} columns={columns} label="Distance before drag changes" />
      <Notes
        title="Reading this"
        items={[
          "A short bar means drag can change quickly with that size. It does not say the size is important.",
          `The fit assumes ${(data.noise_sd_m2 * 10000).toFixed(3)} cm² of noise. That number is fitted, not measured by repeating runs.`,
          `Repeated inputs in the data: ${data.repeat_inputs}.`,
        ]}
      />
    </div>
  );
}
