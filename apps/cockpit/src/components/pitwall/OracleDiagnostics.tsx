"use client";

import { useQuery } from "@tanstack/react-query";
import { ScatterChart } from "echarts/charts";
import { ToolboxComponent } from "echarts/components";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { Fold, Notes } from "@/components/ui/fold";
import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { getOracleDiagnostics, type OracleDiagnostics as Diagnostics } from "@/lib/api/oracle";

echarts.use([ScatterChart, ToolboxComponent]);
type Row = Diagnostics["rows"][number];
const COLUMNS: DataColumn<Row>[] = [
  {
    accessorKey: "index",
    header: "Result",
    meta: { numeric: true },
    cell: (c) => Number(c.getValue()) + 1,
  },
  {
    accessorKey: "target_m2",
    header: "Hidden, cm²",
    meta: { numeric: true },
    cell: (c) => (Number(c.getValue()) * 10000).toFixed(2),
  },
  {
    accessorKey: "predicted_m2",
    header: "Guess, cm²",
    meta: { numeric: true },
    cell: (c) => (Number(c.getValue()) * 10000).toFixed(2),
  },
  {
    accessorKey: "error_m2",
    header: "Miss, cm²",
    meta: { numeric: true },
    cell: (c) => (Number(c.getValue()) * 10000).toFixed(2),
  },
  { accessorKey: "provenance", header: "Source" },
];

function PredictionPlot({ data }: { data: Diagnostics }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const values = data.rows
      .flatMap((r) => [r.target_m2, r.predicted_m2, r.lower90_m2, r.upper90_m2])
      .map((v) => v * 10000);
    const lo = Math.min(...values),
      hi = Math.max(...values);
    return {
      animation: false,
      grid: { left: 48, right: 16, top: 38, bottom: 48 },
      tooltip: { ...chartTooltip(t), trigger: "item" },
      toolbox: { feature: { saveAsImage: { type: "png", name: "oracle-loo-predictions" } } },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        name: "Hidden result, cm²",
        nameLocation: "middle",
        nameGap: 30,
        scale: true,
      },
      yAxis: {
        type: "value",
        ...chartAxis(t),
        name: "Guess, cm²",
        nameTextStyle: { color: t.muted, align: "left", padding: [0, 0, 0, -40], fontSize: 12 },
        scale: true,
      },
      series: [
        {
          type: "line",
          data: [
            [lo, lo],
            [hi, hi],
          ],
          symbol: "none",
          lineStyle: { color: t.muted, type: "dashed" },
          silent: true,
        },
        {
          type: "line",
          data: data.rows.flatMap((r) => [
            [r.target_m2 * 10000, r.lower90_m2 * 10000],
            [r.target_m2 * 10000, r.upper90_m2 * 10000],
            null,
          ]),
          symbol: "rect",
          symbolSize: [6, 2],
          lineStyle: { color: t.muted, width: 1 },
          itemStyle: { color: t.muted },
          tooltip: { show: false },
        },
        {
          type: "scatter",
          name: "Held-out target",
          data: data.rows.map((r) => [r.target_m2 * 10000, r.predicted_m2 * 10000, r.index + 1]),
          symbolSize: 8,
          itemStyle: { color: t.brand },
          tooltip: {
            formatter: (p: { value: number[] }) =>
              `Result ${p.value[2]}<br/>Hidden ${p.value[0].toFixed(2)} cm²<br/>Guess ${p.value[1].toFixed(2)} cm²`,
          },
        },
      ],
    };
  }, [data]);
  return (
    <div
      ref={host}
      className="h-80 min-w-0"
      role="img"
      aria-label="Leave-one-out predicted versus stored target CdA with 90 percent predictive intervals"
    />
  );
}

function CoveragePlot({ data }: { data: Diagnostics }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 48, right: 16, top: 38, bottom: 48 },
      tooltip: { ...chartTooltip(t), trigger: "item" },
      toolbox: { feature: { saveAsImage: { type: "png", name: "oracle-loo-coverage" } } },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        min: 0,
        max: 100,
        name: "Range should catch, %",
        nameLocation: "middle",
        nameGap: 30,
      },
      yAxis: {
        type: "value",
        ...chartAxis(t),
        min: 0,
        max: 100,
        name: "Range caught, %",
        nameTextStyle: { color: t.muted, align: "left", padding: [0, 0, 0, -40], fontSize: 12 },
      },
      series: [
        {
          type: "line",
          data: [
            [0, 0],
            [100, 100],
          ],
          symbol: "none",
          lineStyle: { color: t.muted, type: "dashed" },
          silent: true,
        },
        {
          type: "line",
          data: data.coverage.flatMap((r) => [
            [r.nominal * 100, r.lower95 * 100],
            [r.nominal * 100, r.upper95 * 100],
            null,
          ]),
          symbol: "rect",
          symbolSize: [6, 2],
          lineStyle: { color: t.muted, width: 1 },
          itemStyle: { color: t.muted },
          tooltip: { show: false },
        },
        {
          type: "scatter",
          data: data.coverage.map((r) => [r.nominal * 100, r.observed * 100, r.count]),
          symbolSize: 9,
          itemStyle: { color: t.brand },
          tooltip: {
            formatter: (p: { value: number[] }) =>
              `Should catch ${p.value[0].toFixed(0)}%<br/>Caught ${p.value[1].toFixed(1)}% (${p.value[2]}/${data.observations})`,
          },
        },
      ],
    };
  }, [data]);
  return (
    <div
      ref={host}
      className="h-80 min-w-0"
      role="img"
      aria-label="Nominal versus observed leave-one-out interval coverage with Wilson confidence intervals"
    />
  );
}

export function OracleDiagnostics() {
  const q = useQuery({
    queryKey: ["oracle-diagnostics"],
    queryFn: getOracleDiagnostics,
    staleTime: 60000,
  });
  const data = q.data;
  const ninety = data?.coverage.find((row) => Math.abs(row.nominal - 0.9) < 1e-6);
  return (
    <Panel
      title="Can the drag model be trusted?"
      description="Each result is hidden in turn and the model has to guess it. This tests the model against its own data, not against a real car."
      actions={
        data && (
          <ProvenanceBadge value={data.provenance === "synthetic" ? "synthetic" : "predicted"} />
        )
      }
      bodyClassName="space-y-7 p-4 pt-3"
    >
      {q.isPending ? (
        <Skeleton className="h-80" />
      ) : q.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {q.error.message}
        </p>
      ) : (
        data && (
          <>
            <StatRow>
              <Stat
                size="lg"
                label="Typical miss"
                value={(data.mae_m2 * 10000).toFixed(2)}
                unit="cm²"
                hint={`Over ${data.observations} hidden results`}
              />
              {ninety && (
                <Stat
                  size="lg"
                  label="Guesses inside their 90% range"
                  value={`${Math.round(ninety.observed * data.observations)} of ${data.observations}`}
                  tone={ninety.upper95 < 0.9 ? "risk" : "default"}
                  hint={
                    ninety.upper95 < 0.9
                      ? "The model is too sure of itself"
                      : "About as it should be"
                  }
                />
              )}
            </StatRow>
            <div className="grid min-w-0 gap-8 xl:grid-cols-2">
              <section className="min-w-0">
                <h3 className="text-xs text-muted-foreground">
                  Guess against hidden result; on the line is perfect
                </h3>
                <PredictionPlot data={data} />
              </section>
              <section className="min-w-0">
                <h3 className="text-xs text-muted-foreground">
                  How often the range caught the result; below the line is overconfident
                </h3>
                <CoveragePlot data={data} />
              </section>
            </div>
            <Fold title={`All ${data.observations} results`}>
              <DataTable
                data={data.rows}
                columns={COLUMNS}
                label="Each hidden result and its guess"
              />
            </Fold>
            <Notes items={data.assumptions} />
          </>
        )
      )}
    </Panel>
  );
}
