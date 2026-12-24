"use client";

import { Info } from "@phosphor-icons/react";
import { ScatterChart } from "echarts/charts";
import { BuildNextControls } from "@/components/pitwall/BuildNextControls";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { Popover, PopoverPopup, PopoverTrigger } from "@/components/ui/popover";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { Table } from "@/components/ui/table";
import type { LabReport } from "@/lib/api/lab";

echarts.use([ScatterChart]);

const TONES = { ok: "ok", risk: "risk", danger: "danger" } as const;
const tone = (value: string) =>
  value === "ok" || value === "risk" || value === "danger" ? TONES[value] : "default";

/** Click for proof: where a number came from and how far to trust it. */
function Proof({ label, text }: { label: string; text: string }) {
  if (!text) return label;
  return (
    <Popover>
      <PopoverTrigger className="inline-flex items-center gap-1 rounded text-left outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring">
        {label}
        <Info className="size-3.5 shrink-0" aria-label="Where this comes from" />
      </PopoverTrigger>
      <PopoverPopup width="md">
        <p className="text-xs leading-relaxed text-text-2">{text}</p>
      </PopoverPopup>
    </Popover>
  );
}

function ReportChart({ chart }: { chart: LabReport["charts"][number] }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const axis = (name: string) => ({
      ...chartAxis(t),
      type: "value" as const,
      name,
      scale: true,
    });
    return {
      grid: { left: 48, right: 16, top: 36, bottom: 40 },
      tooltip: { ...chartTooltip(t), trigger: "item" },
      legend: { top: 0, textStyle: { color: t.muted } },
      xAxis: { ...axis(chart.x), nameLocation: "middle", nameGap: 28 },
      yAxis: axis(chart.y),
      series: chart.series.map((s) => ({
        name: s.name,
        type: s.type === "scatter" ? "scatter" : "line",
        data: s.points,
        showSymbol: s.type === "scatter",
        symbolSize: 8,
      })),
    };
  }, [chart]);
  return <div ref={host} role="img" aria-label={chart.title} className="h-64 w-full" />;
}

export function ReportView({ report }: { report: LabReport }) {
  return (
    <div className="grid content-start gap-3">
      {report.stats.length > 0 && (
        <Panel
          title="Result"
          actions={<ProvenanceBadge value={report.provenance} />}
          bodyClassName="p-4 pt-2"
        >
          <StatRow>
            {report.stats.map((s) => (
              <Stat
                key={s.label}
                label={
                  <Proof
                    label={s.label}
                    text={
                      s.proof ||
                      `Calculated by this tool from its inputs; marked ${report.provenance}.`
                    }
                  />
                }
                value={s.value}
                unit={s.unit}
                tone={tone(s.tone)}
                size="sm"
              />
            ))}
          </StatRow>
          {report.build_unit && (
            <div className="mt-4">
              <BuildNextControls
                key={report.build_unit.join(",")}
                unit={report.build_unit}
                variant="secondary"
              />
            </div>
          )}
        </Panel>
      )}
      {report.charts.map((c) => (
        <Panel key={c.title} title={c.title} bodyClassName="p-3">
          <ReportChart chart={c} />
        </Panel>
      ))}
      {report.tables.map((t) => (
        <Panel key={t.title} title={t.title} bodyClassName="overflow-x-auto p-3 pt-0">
          <Table>
            <thead>
              <tr>
                {t.columns.map((c) => (
                  <th key={c} scope="col" className="text-left">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {t.rows.map((row, i) => (
                // oxlint-disable-next-line react/no-array-index-key
                <tr key={i}>
                  {row.map((cell, j) => (
                    // oxlint-disable-next-line react/no-array-index-key
                    <td key={j} className="align-top">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
      ))}
      {report.notes.length > 0 && (
        <ul className="list-disc space-y-1 pl-5 text-xs leading-relaxed text-muted-foreground">
          {report.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
