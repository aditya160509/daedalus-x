"use client";

import { Table } from "@/components/ui/table";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Fold, Notes } from "@/components/ui/fold";
import { Stat } from "@/components/ui/stat";
import { Panel, ProvenanceBadge, SegmentedControl, Skeleton } from "@/components/ui/primitives";
import { chartTheme, chartTooltip, echarts, useECharts } from "@/components/charts/useECharts";
import { GpParameters } from "./GpParameters";
import { ToolboxComponent } from "echarts/components";
import { getOracleSensitivity, type OracleSensitivity } from "@/lib/api/oracle";
import { fmt, fmtCm2 } from "@/lib/format";
import { variableName } from "@/lib/names";

echarts.use([ToolboxComponent]);

function SensitivityChart({ data }: { data: OracleSensitivity }) {
  const sobol = data.method === "sobol",
    scale = sobol ? 1 : 1e4;
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      textStyle: { fontFamily: t.mono, color: t.muted },
      toolbox: {
        feature: { saveAsImage: { type: "png", name: `oracle-${data.method}-sensitivity` } },
      },
      grid: { left: 0, right: 24, top: 36, bottom: 28, containLabel: true },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: unknown) =>
          typeof v === "number"
            ? sobol
              ? `${(v * 100).toFixed(0)}%`
              : `${v.toFixed(2)} cm²`
            : "—",
      },
      legend: {
        data: sobol ? ["On its own", "With the others"] : ["Average effect", "Spread"],
        textStyle: { color: t.muted, fontSize: 12 },
        left: 0,
        top: 0,
        itemWidth: 10,
        itemHeight: 10,
      },
      xAxis: {
        type: "value",
        name: sobol ? "Share of the change in drag" : "Change in drag area, cm²",
        nameLocation: "middle",
        nameGap: 25,
        nameTextStyle: { color: t.muted, fontSize: 12 },
        axisLabel: {
          color: t.muted,
          fontSize: 12,
          ...(sobol ? { formatter: (v: number) => `${Math.round(v * 100)}%` } : {}),
        },
        splitLine: { lineStyle: { color: t.line } },
      },
      yAxis: {
        type: "category",
        inverse: true,
        data: data.rows.map((row) => variableName(row.name)),
        axisLabel: { color: t.text2, fontSize: 12 },
        axisLine: { show: false },
        axisTick: { show: false },
      },
      series: [
        {
          name: sobol ? "On its own" : "Average effect",
          type: "bar",
          barMaxWidth: 14,
          itemStyle: { color: t.brand },
          data: data.rows.map((row) =>
            sobol ? (row.first_order ?? null) : row.mu_star == null ? null : row.mu_star * scale,
          ),
        },
        {
          name: sobol ? "With the others" : "Spread",
          type: "bar",
          barMaxWidth: 14,
          itemStyle: { color: t.lineStrong },
          data: data.rows.map((row) =>
            sobol ? (row.total_order ?? null) : row.sigma == null ? null : row.sigma * scale,
          ),
        },
      ],
    };
  }, [data]);
  return (
    <div
      ref={host}
      className="h-80 min-h-72 w-full"
      role="img"
      aria-label="Effect of each size on predicted drag area"
    />
  );
}

export function SensitivityPanel() {
  const [method, setMethod] = useState<"sobol" | "morris">("sobol");
  const result = useQuery({
    queryKey: ["oracle-sensitivity", method],
    queryFn: () => getOracleSensitivity(method),
    staleTime: 60_000,
  });
  const data = result.data;
  const sobol = method === "sobol";
  const weight = (row: OracleSensitivity["rows"][number]) =>
    (sobol ? row.total_order : row.mu_star) ?? -Infinity;
  const top = data?.rows.toSorted((a, b) => weight(b) - weight(a))[0];
  return (
    <Panel
      title="Which size matters most?"
      description="Changes each size across its whole range and watches the predicted drag. It describes the drag model, so it is only as good as the results behind it."
      actions={
        <>
          <SegmentedControl
            label="Method"
            value={method}
            onChange={setMethod}
            options={[
              { value: "sobol", label: "Share of change" },
              { value: "morris", label: "Size of effect" },
            ]}
          />
          {data && (
            <ProvenanceBadge value={data.provenance === "synthetic" ? "synthetic" : "estimated"} />
          )}
        </>
      }
      bodyClassName="space-y-6 p-4 pt-3"
    >
      {result.isError ? (
        <div role="alert" className="text-sm">
          {result.error.message}{" "}
          <Button variant="link" onClick={() => void result.refetch()}>
            Retry
          </Button>
        </div>
      ) : !data ? (
        <Skeleton className="h-80" />
      ) : (
        <>
          {top && (
            <Stat
              label={
                sobol
                  ? "Causes the most change in drag, on its own or with others"
                  : "Moves drag the most"
              }
              value={variableName(top.name)}
              hint={
                sobol
                  ? `${fmt((top.total_order ?? 0) * 100, 0)}% of the change, ± ${fmt((top.total_order_ci95 ?? 0) * 100, 0)}`
                  : `${fmt((top.mu_star ?? 0) * 1e4, 2)} cm² on average, ± ${fmt((top.mu_star_ci95 ?? 0) * 1e4, 2)}`
              }
            />
          )}
          <SensitivityChart data={data} />
          <Fold title="Values and ranges">
            <Table aria-label="Effect of each size" className="text-left">
              <thead className="text-muted-foreground">
                <tr>
                  <th scope="col" className="py-1.5 font-normal">
                    Size
                  </th>
                  <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                    {sobol ? "On its own" : "Average effect, cm²"}
                  </th>
                  <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                    {sobol ? "With the others" : "Spread, cm²"}
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={row.name} className="border-t border-border">
                    <td className="py-2.5">{variableName(row.name)}</td>
                    <td className="py-2.5 pl-4 text-right whitespace-nowrap">
                      {sobol
                        ? `${fmt(row.first_order)} ± ${fmt(row.first_order_ci95)}`
                        : `${fmtCm2(row.mu_star)} ± ${fmtCm2(row.mu_star_ci95)}`}
                    </td>
                    <td className="py-2.5 pl-4 text-right whitespace-nowrap">
                      {sobol
                        ? `${fmt(row.total_order)} ± ${fmt(row.total_order_ci95)}`
                        : fmtCm2(row.sigma)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Fold>
          <Fold title="How quickly drag changes with each size">
            <GpParameters data={data.gp} />
          </Fold>
          <Notes
            title="How this was worked out"
            items={[
              `${data.samples.toLocaleString("en-GB")} model evaluations from ${data.observations} drag results, seed ${data.seed}.`,
              sobol
                ? "Sobol indices. Small negative values come from sampling and are left as they are."
                : "Morris screening. A large spread means the effect depends on the other sizes.",
              "Ranges are 95% confidence intervals of the sampling, not of the real car.",
            ]}
          />
        </>
      )}
    </Panel>
  );
}
