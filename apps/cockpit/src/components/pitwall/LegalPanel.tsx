"use client";

import { DimensionalWhatIf } from "./DimensionalWhatIf";
import { ForgeInspection } from "./ForgeInspection";
import { useDeferredValue, useMemo, useState } from "react";
import type { CustomSeriesRenderItemAPI, CustomSeriesRenderItemParams } from "echarts";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  getForgeChecks,
  getForgeRisk,
  measureForge,
  type ForgeRisk,
  type RuleCheck,
} from "@/lib/api/forge";
import { chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Fold, Notes } from "@/components/ui/fold";
import {
  NumberField,
  Panel,
  ProvenanceBadge,
  SegmentedControl,
  Skeleton,
} from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { fmt, fmtPct } from "@/lib/format";
import { plainNote, rulebookName } from "@/lib/names";
import {
  marginBand,
  orderRiskRows,
  RISK_ORDER_OPTIONS,
  type MarginBand,
  type RiskOrder,
} from "@/lib/forgeMargin";
import { cn } from "@/lib/utils";

const DOT: Record<RuleCheck["state"], string> = {
  fail_cad: "bg-destructive",
  at_risk: "bg-risk",
  pass_cad_only: "bg-ok",
  manual_review: "bg-line-strong",
};
const RULE_STATE: Record<RuleCheck["state"], string> = {
  fail_cad: "Fails",
  at_risk: "At risk",
  pass_cad_only: "Passes in CAD",
  manual_review: "Check by hand",
};
const ORDER: RuleCheck["state"][] = ["fail_cad", "at_risk", "manual_review", "pass_cad_only"];

const limit = (c: Pick<RuleCheck, "min" | "max">) =>
  c.min != null && c.max != null
    ? `${c.min}–${c.max}`
    : c.min != null
      ? `≥ ${c.min}`
      : c.max != null
        ? `≤ ${c.max}`
        : "";

type RiskRow = ForgeRisk["rules"][number];

const RISK_COLUMNS: DataColumn<RiskRow>[] = [
  {
    accessorKey: "rule_id",
    header: "Rule",
    cell: (cell) => (
      <span>
        <span className="text-muted-foreground">{String(cell.getValue())}</span>{" "}
        {cell.row.original.name}
        <span className="block text-xs text-muted-foreground">Page {cell.row.original.page}</span>
      </span>
    ),
  },
  {
    accessorKey: "pass_probability",
    header: "Chance to pass",
    meta: { numeric: true },
    cell: (cell) => `${(Number(cell.getValue()) * 100).toFixed(1)}%`,
  },
  {
    accessorKey: "sigma",
    header: "Assumed spread",
    meta: { numeric: true },
    cell: (cell) => `${Number(cell.getValue()).toFixed(3)} ${cell.row.original.unit}`,
  },
  {
    accessorKey: "expected_points_lost",
    header: "Points lost on average",
    meta: { numeric: true },
    cell: (cell) => {
      const value = cell.getValue();
      return typeof value === "number" ? fmt(value, 2) : "not stated";
    },
  },
];

function RuleMarginChart({ checks, risk }: { checks: RuleCheck[]; risk: ForgeRisk }) {
  const bands = useMemo(() => {
    const sigmaById = new Map(risk.rules.map((row) => [row.rule_id, row.sigma]));
    return checks
      .map((check) =>
        marginBand(
          check,
          sigmaById.get(check.rule_id) ?? (check.unit === "mm" ? risk.sigma_mm : null),
        ),
      )
      .filter((band): band is MarginBand => band != null)
      .toSorted((a, b) => a.pct - b.pct);
  }, [checks, risk]);
  const host = useECharts(() => {
    const theme = chartTheme();
    return {
      animation: false,
      grid: { left: 58, right: 18, top: 30, bottom: 42, containLabel: false },
      toolbox: {
        feature: {
          saveAsImage: { type: "png", name: "forge-rule-margin-bands", pixelRatio: 2 },
        },
      },
      tooltip: {
        ...chartTooltip(theme),
        trigger: "axis",
        axisPointer: { type: "shadow" },
        formatter: (params: Array<{ dataIndex: number }>) => {
          const band = bands[params[0]?.dataIndex ?? 0];
          if (!band) return "";
          return [
            `${band.rule_id} · ${band.name} (p.${band.page})`,
            `Margin ${band.margin > 0 ? "+" : ""}${band.margin} ${band.unit} = ${band.pct.toFixed(1)}% of allowed span`,
            `Likely range ${band.band_low_pct.toFixed(1)}% to ${band.band_high_pct.toFixed(1)}%`,
          ].join("<br/>");
        },
      },
      xAxis: {
        type: "value",
        name: "% of allowed span",
        nameTextStyle: { color: theme.muted, fontSize: 12 },
        axisLabel: { color: theme.muted, fontSize: 12, formatter: "{value}%" },
        axisLine: { show: true, onZero: true, lineStyle: { color: theme.lineStrong } },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: theme.line, opacity: 0.45 } },
      },
      yAxis: {
        type: "category",
        inverse: true,
        data: bands.map((band) => band.rule_id),
        axisLabel: { color: theme.muted, fontSize: 12 },
        axisTick: { show: false },
        axisLine: { show: false },
      },
      series: [
        {
          type: "custom",
          silent: true,
          data: bands.map((band, index) => [index, band.band_low_pct, band.band_high_pct]),
          renderItem: (_params: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI) => {
            const index = Number(api.value(0));
            const low = Number(api.value(1));
            const high = Number(api.value(2));
            const start = api.coord([low, index]);
            const end = api.coord([high, index]);
            return {
              type: "rect",
              shape: {
                x: start[0],
                y: start[1] - 6,
                width: Math.max(1, end[0] - start[0]),
                height: 12,
              },
              style: { fill: theme.lineStrong, opacity: 0.22 },
            };
          },
        },
        {
          type: "bar",
          barMaxWidth: 10,
          data: bands.map((band) => ({
            value: band.pct,
            itemStyle: {
              color: band.pct < 0 ? theme.risk : band.pct < 20 ? theme.brand : theme.ok,
            },
          })),
        },
      ],
    };
  }, [bands]);
  return (
    <div className="space-y-1">
      <div
        ref={host}
        className="w-full"
        style={{ height: Math.max(240, Math.min(520, bands.length * 16 + 120)) }}
        role="img"
        aria-label="Per-rule margin as a percentage of the allowed span, with the declared ±1σ band"
      />
    </div>
  );
}

function RuleRiskChart({ risk, rows }: { risk: ForgeRisk; rows: RiskRow[] }) {
  const host = useECharts(() => {
    const theme = chartTheme();
    return {
      animation: false,
      grid: { left: 54, right: 16, top: 30, bottom: 64, containLabel: false },
      toolbox: {
        feature: {
          saveAsImage: { type: "png", name: "forge-rule-pass-probability", pixelRatio: 2 },
        },
      },
      tooltip: {
        ...chartTooltip(theme),
        trigger: "axis",
        axisPointer: { type: "shadow" },
        formatter: (params: Array<{ dataIndex: number }>) => {
          const row = rows[params[0]?.dataIndex ?? 0];
          if (!row) return "";
          return [
            `${row.rule_id} · ${row.name}`,
            `Pass ${(row.pass_probability * 100).toFixed(1)}% at assumed σ ${row.sigma.toFixed(3)} ${row.unit}`,
            row.expected_points_lost == null
              ? "Expected loss not quantified from the penalty text"
              : `Expected loss ${row.expected_points_lost.toFixed(2)} pts`,
          ].join("<br/>");
        },
      },
      xAxis: {
        type: "category",
        data: rows.map((row) => row.rule_id),
        axisLabel: { color: theme.muted, fontSize: 12, rotate: 40, interval: 0 },
        axisTick: { show: false },
        axisLine: { lineStyle: { color: theme.line } },
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 100,
        name: "pass probability (%)",
        nameTextStyle: { color: theme.muted, fontSize: 12 },
        axisLabel: { color: theme.muted, fontSize: 12, formatter: "{value}%" },
        splitLine: { lineStyle: { color: theme.line, opacity: 0.5 } },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 18,
          data: rows.map((row) => ({
            value: row.pass_probability * 100,
            itemStyle: {
              color:
                row.pass_probability < 0.8
                  ? theme.risk
                  : row.pass_probability < 0.95
                    ? theme.brand
                    : theme.ok,
            },
          })),
        },
      ],
    };
  }, [risk, rows]);
  return (
    <div
      ref={host}
      className="w-full"
      role="img"
      aria-label="Per-rule manufacturing pass probability in the selected order"
      style={{ height: Math.max(240, Math.min(520, rows.length * 18 + 110)) }}
    />
  );
}

const ORDER_OPTIONS = RISK_ORDER_OPTIONS.map((option) => ({
  ...option,
  label: { expected: "Most points", probability: "Least likely", rulebook: "Rulebook" }[
    option.value
  ],
}));

/** What the workshop's accuracy does to the rules: a question of its own, so a panel of its own. */
function MakingRisk({ design, checks }: { design: string; checks: RuleCheck[] }) {
  const [sigma, setSigma] = useState(0.05);
  const [order, setOrder] = useState<RiskOrder>("expected");
  const usable = useDeferredValue(Number.isFinite(sigma) && sigma > 0 ? sigma : 0.05);
  const risk = useQuery({
    queryKey: ["forge-risk", design, usable],
    queryFn: () => getForgeRisk(design, usable),
    staleTime: 30_000,
    placeholderData: (previous) => previous,
  });
  const data = risk.data;
  const rows = useMemo(() => orderRiskRows(data?.rules ?? [], order), [data?.rules, order]);
  return (
    <Panel
      title="Will it still pass once made?"
      description="Every measured size is varied by the making spread you enter, 20,000 times. The spread is your assumption until you measure real parts."
      actions={<ProvenanceBadge value="estimated" />}
      bodyClassName="space-y-6 p-4 pt-3"
    >
      <div className="max-w-xs">
        <NumberField
          id="forge-sigma"
          label="Making spread, 1σ"
          unit="mm"
          value={sigma}
          onChange={setSigma}
          min={0.001}
          max={1}
          step={0.005}
        />
      </div>
      {risk.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {risk.error.message}
        </p>
      ) : !data ? (
        <Skeleton className="h-24" />
      ) : (
        <>
          <StatRow>
            <Stat
              label="Chance every checked rule passes"
              value={fmtPct(data.overall_pass_probability, 0)}
              unit="%"
              tone={
                data.overall_pass_probability < 0.8
                  ? "danger"
                  : data.overall_pass_probability < 0.95
                    ? "risk"
                    : "ok"
              }
            />
            <Stat
              label="Points lost on average"
              value={fmt(data.expected_points_lost, 1)}
              unit="pts"
            />
            <Stat
              label="In the worst 5% of builds"
              value={fmt(data.cvar95_points_lost, 1)}
              unit="pts"
            />
          </StatRow>
          <Fold title="Rule by rule" keepMounted={false}>
            <div className="space-y-6">
              <section>
                <h3 className="text-xs text-muted-foreground">
                  Room left, as a share of the allowed range
                </h3>
                <RuleMarginChart checks={checks} risk={data} />
              </section>
              <section className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-xs text-muted-foreground">Chance to pass each rule</h3>
                  <SegmentedControl
                    label="Order rules by"
                    value={order}
                    onChange={setOrder}
                    options={ORDER_OPTIONS}
                  />
                </div>
                <RuleRiskChart risk={data} rows={rows} />
              </section>
              <DataTable
                data={rows}
                columns={RISK_COLUMNS}
                label="Chance to pass each rule"
                empty="No rule has both a CAD size and a spread."
              />
            </div>
          </Fold>
          <Notes
            items={[
              `${data.excluded_rules} rules are left out because they need a hand check or are not a length. They are not counted as passing.`,
              ...data.assumptions,
            ]}
          />
        </>
      )}
    </Panel>
  );
}

const FILTERS = [
  { value: "act", label: "Fix first" },
  { value: "manual", label: "Check by hand" },
  { value: "pass", label: "Passing" },
  { value: "all", label: "All" },
] as const;
type Filter = (typeof FILTERS)[number]["value"];
const inFilter = (state: RuleCheck["state"], filter: Filter) =>
  filter === "all" ||
  (filter === "manual" && state === "manual_review") ||
  (filter === "pass" && state === "pass_cad_only") ||
  (filter === "act" && (state === "fail_cad" || state === "at_risk"));

function RuleRow({ check, onFocus }: { check: RuleCheck; onFocus?: (parts: string[]) => void }) {
  const range = limit(check);
  const body = (
    <>
      {check.name}
      <span className="mt-0.5 block text-xs text-text-3">
        {check.rule_id}, page {check.page}
        {check.note && `. ${plainNote(check.note)}`}
      </span>
    </>
  );
  return (
    <tr className="border-t border-border align-top">
      <td className="w-6 pt-[1.05rem]">
        <span className={cn("block size-1.5 rounded-full", DOT[check.state])} aria-hidden />
        <span className="sr-only">{check.state}</span>
      </td>
      <td className="max-w-prose py-3 pr-4">
        {onFocus && check.parts.length > 0 ? (
          <button
            type="button"
            title="Show in CAD"
            onClick={() => onFocus(check.parts)}
            className="rounded text-left outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
          >
            {body}
          </button>
        ) : (
          body
        )}
      </td>
      <td className="py-3 pr-4 text-right whitespace-nowrap">
        {check.value == null ? (
          <span className="text-text-3">not measured</span>
        ) : (
          <>
            {check.value.toFixed(1)}{" "}
            <span className="text-xs text-muted-foreground">{check.unit}</span>
          </>
        )}
        {range && <span className="mt-0.5 block text-xs text-text-3">allowed {range}</span>}
      </td>
      <td
        className={cn(
          "w-32 py-3 text-right whitespace-nowrap",
          check.state === "fail_cad" && "text-destructive",
          check.state === "at_risk" && "text-risk",
          check.state === "manual_review" && "text-muted-foreground",
        )}
      >
        {check.state === "at_risk" && (check.margin ?? 0) < 0
          ? "Looks over"
          : RULE_STATE[check.state]}
        {check.margin != null && (
          <span className="mt-0.5 block text-xs">
            {Math.abs(check.margin).toFixed(1)} {check.unit}{" "}
            {check.margin < 0 ? "outside" : "to spare"}
          </span>
        )}
      </td>
    </tr>
  );
}

/** Rule checks from CAD. A rule the CAD cannot answer stays "check by hand", never green. */
export function LegalPanel({
  design,
  onFocus,
}: {
  design?: string;
  onFocus?: (parts: string[]) => void;
}) {
  const [picked, setPicked] = useState<Filter | null>(null);
  const q = useQuery({
    queryKey: ["forge", design],
    queryFn: () => getForgeChecks(design!),
    enabled: !!design,
  });
  const measurement = useMutation({
    mutationFn: () => measureForge(design!),
    onSuccess: async (result) => {
      await q.refetch();
      toast.success(`Measured ${result.parts_measured} parts`, {
        description: "Wing sections and wheel contact widths still need checking by hand.",
      });
    },
    onError: (error) => toast.error("Could not measure the CAD", { description: error.message }),
  });
  if (!design) {
    return (
      <Panel title="Rules">
        <p className="p-4 text-sm text-muted-foreground">
          Import a car or pick a design to check it against the rules.
        </p>
      </Panel>
    );
  }
  const checks = (q.data?.checks ?? []).toSorted(
    (a, b) =>
      ORDER.indexOf(a.state) - ORDER.indexOf(b.state) ||
      (a.margin ?? Infinity) - (b.margin ?? Infinity),
  );
  const count = (state: RuleCheck["state"]) => checks.filter((c) => c.state === state).length;
  const fails = count("fail_cad");
  const risks = count("at_risk");
  const points = q.data?.points_at_risk;
  const filter = picked ?? (fails + risks > 0 ? "act" : "manual");
  const shown = checks.filter((c) => inFilter(c.state, filter));

  return (
    <div className="space-y-3">
      <Panel
        title="Rules"
        description={
          q.data &&
          `${rulebookName(q.data.revision)}. Sizes come from CAD, so a pass here still has to be measured on the real car.`
        }
        actions={
          <Button
            size="sm"
            variant="secondary"
            disabled={measurement.isPending || !q.data}
            onClick={() => measurement.mutate()}
            title="Read wing thickness, notch height and similar sizes from the CAD solids"
          >
            {measurement.isPending ? "Measuring…" : "Measure from CAD"}
          </Button>
        }
        bodyClassName="space-y-6 p-4 pt-3"
      >
        {q.isError ? (
          <div role="alert" className="text-sm">
            Could not load the rules. {q.error.message}{" "}
            <Button variant="link" onClick={() => void q.refetch()}>
              Retry
            </Button>
          </div>
        ) : !q.data ? (
          <Skeleton className="h-64" />
        ) : (
          <>
            <StatRow>
              <Stat label="Failing" value={fails} tone={fails ? "danger" : "default"} />
              <Stat label="At risk" value={risks} tone={risks ? "risk" : "default"} />
              <Stat label="Check by hand" value={count("manual_review")} />
              <Stat label="Pass in CAD" value={count("pass_cad_only")} />
              {points && (
                <Stat
                  label="Points at stake"
                  value={fmt(points.failing_points + points.at_risk_points, 0)}
                  unit="pts"
                />
              )}
            </StatRow>
            <div>
              <SegmentedControl
                label="Show rules"
                value={filter}
                onChange={setPicked}
                options={FILTERS}
              />
              {shown.length === 0 ? (
                <p className="pt-4 text-sm text-muted-foreground">Nothing in this group.</p>
              ) : (
                <div className="overflow-x-auto pt-3">
                  <table aria-label="Rule results" className="w-full text-sm">
                    <tbody>
                      {shown.map((c) => (
                        <RuleRow key={c.rule_id} check={c} onFocus={onFocus} />
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        )}
      </Panel>
      {q.data && (
        <>
          <MakingRisk key={`risk-${design}`} design={design} checks={checks} />
          <div className="grid items-start gap-3 @container xl:grid-cols-2">
            <DimensionalWhatIf key={`what-if-${design}`} rules={checks} />
            <ForgeInspection key={design} design={design} rules={checks} />
          </div>
        </>
      )}
    </div>
  );
}
