"use client";

import { Info } from "@phosphor-icons/react";
import { BuildNextControls } from "@/components/pitwall/BuildNextControls";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Popover, PopoverPopup, PopoverTrigger } from "@/components/ui/popover";
import { Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { Table } from "@/components/ui/table";
import type { LabReport } from "@/lib/api/lab";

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

const LINES = ["#2dd4bf", "#e8ecef", "#ff9f43", "#b18cff", "#5b8cff", "#f0705a"];

/** One look for every tool: a cursor that reads all lines at once, and drag or scroll to zoom. */
function ReportChart({ chart }: { chart: LabReport["charts"][number] }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const axis = (name: string) => ({
      ...chartAxis(t),
      type: "value" as const,
      name,
      scale: true,
    });
    const lines = chart.series.filter((s) => s.type !== "scatter").length;
    return {
      color: LINES,
      grid: { left: 56, right: 20, top: 40, bottom: 44 },
      tooltip: {
        ...chartTooltip(t),
        trigger: lines > 0 ? "axis" : "item",
        axisPointer: { type: "cross", label: { backgroundColor: t.popover, color: t.text } },
        valueFormatter: (value: unknown) =>
          typeof value === "number" ? String(Number(value.toPrecision(5))) : String(value),
      },
      legend: {
        top: 0,
        icon: "roundRect",
        itemWidth: 14,
        itemHeight: 3,
        textStyle: { color: t.muted },
      },
      dataZoom: [{ type: "inside", filterMode: "none" }],
      xAxis: { ...axis(chart.x), nameLocation: "middle", nameGap: 28 },
      yAxis: { ...axis(chart.y), nameTextStyle: { color: t.muted, align: "left" } },
      series: chart.series.map((s, i) => ({
        name: s.name,
        type: s.type === "scatter" ? "scatter" : "line",
        data: s.points,
        showSymbol: s.type === "scatter",
        symbolSize: 8,
        lineStyle: { width: 2 },
        emphasis: { focus: "series" },
        ...(lines === 1 &&
          s.type !== "scatter" && { areaStyle: { color: LINES[i % LINES.length], opacity: 0.12 } }),
      })),
    };
  }, [chart]);
  return <div ref={host} role="img" aria-label={chart.title} className="h-80 w-full" />;
}

/** The value of a cell that is only a number, or null. */
const numberIn = (cell: string) => {
  const text = cell.trim().replaceAll(",", "").replace("−", "-");
  return text !== "" && Number.isFinite(Number(text)) ? Number(text) : null;
};

/** Per column, its lowest and highest number, or null where it holds words. "—" counts as empty. */
const columnRanges = (rows: string[][]) =>
  (rows[0] ?? []).map((_, j) => {
    const cells = rows.map((row) => row[j]).filter((cell) => cell !== "—");
    const values = cells.map(numberIn).filter((v) => v !== null);
    return cells.length > 0 && values.length === cells.length
      ? { low: Math.min(...values), high: Math.max(...values) }
      : null;
  });

/** Numbers line up on the right and are shaded low to high, like a timing screen. */
function ReportTable({ table }: { table: LabReport["tables"][number] }) {
  const ranges = columnRanges(table.rows);
  const shade = (cell: string, range: { low: number; high: number }) => {
    const value = numberIn(cell);
    if (value === null || range.high === range.low || table.rows.length < 3) return undefined;
    const share = (value - range.low) / (range.high - range.low);
    return {
      background: `color-mix(in oklab, var(--brand) ${Math.round(4 + 34 * share)}%, transparent)`,
    };
  };
  return (
    <Table>
      <thead>
        <tr>
          {table.columns.map((c, j) => (
            <th key={c} scope="col" className={ranges[j] ? "px-3 text-right" : "px-3 text-left"}>
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {table.rows.map((row, i) => (
          // oxlint-disable-next-line react/no-array-index-key
          <tr key={i}>
            {row.map((cell, j) => {
              const range = ranges[j];
              return (
                <td
                  // oxlint-disable-next-line react/no-array-index-key
                  key={j}
                  className={
                    range ? "px-3 py-1.5 text-right align-top tabular" : "px-3 py-1.5 align-top"
                  }
                  style={range ? shade(cell, range) : undefined}
                >
                  {cell}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </Table>
  );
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
          <ReportTable table={t} />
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
