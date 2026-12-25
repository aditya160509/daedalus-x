"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Button } from "@/components/ui/button";
import { Panel, ProvenanceBadge, SegmentedControl, Skeleton } from "@/components/ui/primitives";
import { Stat } from "@/components/ui/stat";
import { Table } from "@/components/ui/table";
import {
  getForgeChecks,
  getForgeFrontier,
  type ForgeFrontier,
  type RuleCheck,
} from "@/lib/api/forge";
import { plainNote } from "@/lib/names";
import { useSeason } from "@/lib/season";
import { cn } from "@/lib/utils";

type Row = ForgeFrontier["rows"][number] & { check: RuleCheck };

function MarginChart({ rows, unit }: { rows: Row[]; unit: string }) {
  const host = useECharts(() => {
    const theme = chartTheme();
    return {
      animation: false,
      grid: { left: 0, right: 16, top: 4, bottom: 30, containLabel: true },
      tooltip: {
        ...chartTooltip(theme),
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (value: unknown) =>
          typeof value === "number" ? `${value.toFixed(2)} ${unit}` : "—",
      },
      xAxis: {
        type: "value",
        ...chartAxis(theme),
        name: `Room left, ${unit}`,
        nameLocation: "middle",
        nameGap: 26,
      },
      yAxis: {
        type: "category",
        ...chartAxis(theme),
        inverse: true,
        data: rows.map((row) => row.name),
        // Names sit in a fixed column, so bars on the negative side never run under them.
        axisLabel: { color: theme.text2, fontSize: 12, width: 230, overflow: "truncate" },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 12,
          data: rows.map((row) => ({
            value: row.headroom,
            itemStyle: { color: row.headroom < 0 ? theme.risk : theme.brand, borderRadius: 2 },
          })),
        },
      ],
    };
  }, [rows, unit]);
  return (
    <div
      ref={host}
      role="img"
      aria-label={`Room left to each rule limit in ${unit}; values are in the table below`}
      style={{ height: Math.max(180, rows.length * 28 + 50) }}
      className="w-full"
    />
  );
}

export function FrontierPanel({
  design,
  onFocus,
}: {
  design?: string;
  onFocus: (parts: string[]) => void;
}) {
  const [selectedUnit, setSelectedUnit] = useState<string | null>(null);
  const [season] = useSeason();
  const frontier = useQuery({
    queryKey: ["forge-frontier", design, season],
    queryFn: () => getForgeFrontier(design!, season),
    enabled: !!design,
  });
  const checks = useQuery({
    queryKey: ["forge", design, season],
    queryFn: () => getForgeChecks(design!, season),
    enabled: !!design,
  });
  const rows: Row[] = (frontier.data?.rows ?? []).flatMap((row) => {
    const check = checks.data?.checks.find((c) => c.rule_id === row.rule_id);
    return check ? [{ ...row, check }] : [];
  });
  const units = [...new Set(rows.map((row) => row.unit))];
  const unit = selectedUnit && units.includes(selectedUnit) ? selectedUnit : (units[0] ?? "");
  const visible = rows.filter((row) => row.unit === unit);
  return (
    <Panel
      title="How close is each limit?"
      description="Room between the CAD size and its nearest rule limit, tightest first. CAD sizes are estimates, so check them on the real car."
      actions={
        <>
          {units.length > 1 && (
            <SegmentedControl
              label="Unit"
              value={unit}
              onChange={setSelectedUnit}
              options={units.map((u) => ({ value: u, label: u || "no unit" }))}
            />
          )}
          <ProvenanceBadge
            value="estimated"
            title="Sizes read from CAD, some of them approximate"
          />
        </>
      }
      bodyClassName="space-y-7 p-4 pt-3"
    >
      {!design ? (
        <p className="text-sm text-muted-foreground">Pick a design to see its limits.</p>
      ) : frontier.isError || checks.isError ? (
        <div role="alert" className="text-sm">
          {(frontier.error ?? checks.error)?.message}{" "}
          <Button
            variant="link"
            onClick={() => {
              void frontier.refetch();
              void checks.refetch();
            }}
          >
            Retry
          </Button>
        </div>
      ) : !frontier.data || !checks.data ? (
        <Skeleton className="h-64" />
      ) : !visible.length ? (
        <p className="text-sm text-muted-foreground">
          No rule could be measured from this CAD. Use Measure from CAD on the Rules tab.
        </p>
      ) : (
        <>
          <Stat
            size="lg"
            label={`Tightest: ${visible[0].name}`}
            value={Math.abs(visible[0].headroom).toFixed(1)}
            unit={`${visible[0].unit} ${visible[0].headroom < 0 ? "outside the limit" : "to spare"}`}
            tone={visible[0].headroom < 0 ? "risk" : "default"}
            hint={`${checks.data.checks.filter((c) => c.margin === null).length} more rules cannot be measured from CAD`}
          />
          <MarginChart rows={visible} unit={unit} />
          <Table aria-label="Room to each limit" className="text-sm">
            <thead className="text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="py-1.5 text-left font-normal">
                  Rule
                </th>
                <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                  In CAD
                </th>
                <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                  Nearest limit
                </th>
                <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                  Room
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={row.rule_id} className="border-t border-border align-top">
                  <td className="py-3">
                    {row.check.parts.length > 0 ? (
                      <button
                        type="button"
                        title="Show in CAD"
                        onClick={() => onFocus(row.check.parts)}
                        className="rounded text-left outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {row.name}
                      </button>
                    ) : (
                      row.name
                    )}
                    <span className="mt-0.5 block text-xs text-text-3">
                      {row.rule_id}, page {row.check.page}
                      {row.check.note && `. ${plainNote(row.check.note)}`}
                    </span>
                  </td>
                  <td className="py-3 pl-4 text-right whitespace-nowrap">
                    {row.check.value?.toFixed(1)}
                  </td>
                  <td className="py-3 pl-4 text-right whitespace-nowrap text-muted-foreground">
                    {row.limit_side === "min" ? `min ${row.check.min}` : `max ${row.check.max}`}
                  </td>
                  <td
                    className={cn(
                      "py-3 pl-4 text-right whitespace-nowrap",
                      row.headroom < 0 && "text-risk",
                    )}
                  >
                    {row.headroom > 0 ? "+" : ""}
                    {row.headroom.toFixed(1)}{" "}
                    <span className="text-xs text-muted-foreground">{row.unit}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
        </>
      )}
    </Panel>
  );
}
