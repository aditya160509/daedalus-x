"use client";

import { useDeferredValue, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import {
  Metric,
  NumberField,
  Panel,
  ProvenanceBadge,
  SegmentedControl,
  Skeleton,
} from "@/components/ui/primitives";
import { getForgeClasses, type ForgeClasses } from "@/lib/api/forge";
import { fmt, fmtPct } from "@/lib/format";
import { useSeason } from "@/lib/season";
import { cn } from "@/lib/utils";

type Row = ForgeClasses["summary"]["rows"][number];
type Totals = ForgeClasses["summary"]["classes"][number];

const STATE_LABEL: Record<Row["state"], string> = {
  fail_cad: "Fail",
  guard_band: "Inside tool error",
  at_risk: "Within 1 mm",
  pass_cad_only: "Pass (CAD only)",
  manual_review: "Measure by hand",
};
const STATE_TONE: Record<Row["state"], string> = {
  fail_cad: "text-destructive",
  guard_band: "text-risk",
  at_risk: "text-risk",
  pass_cad_only: "text-ok",
  manual_review: "text-muted-foreground",
};
const CAR_OPTIONS = [
  { value: "2", label: "Both cars" },
  { value: "1", label: "One car" },
] as const;

const points = (value: number | null) => (value == null ? "not stated" : fmt(value, 1));

const TOTAL_COLUMNS: DataColumn<Totals>[] = [
  {
    accessorKey: "rule_class",
    header: "Class",
    cell: (cell) => <span className="capitalize">{String(cell.getValue())}</span>,
  },
  { accessorKey: "rules", header: "Rules", meta: { numeric: true } },
  { accessorKey: "failing", header: "Failing", meta: { numeric: true } },
  { accessorKey: "inside_guard_band", header: "Inside tool error", meta: { numeric: true } },
  { accessorKey: "manual_review", header: "To measure", meta: { numeric: true } },
  {
    accessorKey: "failing_points",
    header: "Points lost",
    meta: { numeric: true },
    cell: (cell) => fmt(Number(cell.getValue()), 1),
  },
  {
    accessorKey: "failing_points_if_rectified",
    header: "If rectified",
    meta: { numeric: true },
    cell: (cell) => fmt(Number(cell.getValue()), 1),
  },
  {
    accessorKey: "exposed_points",
    header: "Exposed",
    meta: { numeric: true },
    cell: (cell) => fmt(Number(cell.getValue()), 1),
  },
];

const ROW_COLUMNS: DataColumn<Row>[] = [
  {
    accessorKey: "rule_id",
    header: "Rule",
    cell: (cell) => (
      <span>
        <span className="font-mono text-muted-foreground">{String(cell.getValue())}</span>{" "}
        {cell.row.original.name}
        <span className="block text-2xs text-muted-foreground capitalize">
          {cell.row.original.rule_class} · page {cell.row.original.page}
          {cell.row.original.rectify && " · half penalty if fixed in service"}
        </span>
      </span>
    ),
  },
  {
    accessorKey: "state",
    header: "State",
    cell: (cell) => (
      <span className={STATE_TONE[cell.row.original.state]}>
        {STATE_LABEL[cell.row.original.state]}
      </span>
    ),
  },
  {
    accessorKey: "guarded_margin",
    header: "Margin after tool error",
    meta: { numeric: true },
    cell: (cell) => {
      const value = cell.getValue();
      return typeof value === "number"
        ? `${value > 0 ? "+" : ""}${value.toFixed(2)} ${cell.row.original.unit}`
        : "—";
    },
  },
  {
    accessorKey: "count",
    header: "Charged on",
    cell: (cell) => {
      const row = cell.row.original;
      if (row.per === "car") return "car";
      return `${row.count_is_minimum ? "at least " : ""}${row.count} × ${row.per}`;
    },
  },
  {
    accessorKey: "points",
    header: "Points",
    meta: { numeric: true },
    cell: (cell) => {
      const row = cell.row.original;
      if (row.state === "pass_cad_only" || row.state === "manual_review") return "—";
      return row.rectify && row.points != null
        ? `${points(row.points)} (${points(row.points_if_rectified)} fixed)`
        : points(row.points);
    },
  },
];

function Eligibility({ summary }: { summary: ForgeClasses["summary"] }) {
  const failed = summary.award_eligibility === "ineligible";
  return (
    <div
      role="status"
      className={cn(
        "rounded-lg border px-3 py-2 text-sm",
        failed ? "border-destructive/50 text-destructive" : "border-border",
      )}
    >
      {failed ? (
        <>
          <strong>Not eligible for Fastest Car or Best Engineered Car.</strong> Performance rule
          {summary.performance_failures.length > 1 ? "s" : ""}{" "}
          {summary.performance_failures.join(", ")} fail in CAD (T2.4.2).
          {summary.knockout_round_one_only &&
            " With both cars failing, a top-16 team is out after round one of the knock-out (C3.6.2)."}
        </>
      ) : (
        <>
          <strong>No Performance rule fails in CAD.</strong> Award eligibility is not proven:{" "}
          {summary.performance_rules_unverified} Performance rules still need a physical check.
        </>
      )}
    </div>
  );
}

/** FORGE by rule class: what a failure costs, what a service fix saves, and award eligibility. */
export function ClassPanel({ design }: { design?: string }) {
  const [guard, setGuard] = useState(0.1);
  const [sigma, setSigma] = useState(0.05);
  const [cars, setCars] = useState<(typeof CAR_OPTIONS)[number]["value"]>("2");
  const guardMm = useDeferredValue(
    Number.isFinite(guard) && guard >= 0 && guard <= 5 ? guard : 0.1,
  );
  const sigmaMm = useDeferredValue(
    Number.isFinite(sigma) && sigma > 0 && sigma <= 1 ? sigma : 0.05,
  );
  const [season] = useSeason();
  const q = useQuery({
    queryKey: ["forge-classes", design, season, guardMm, sigmaMm, cars],
    queryFn: () => getForgeClasses(design!, season, guardMm, sigmaMm, Number(cars)),
    enabled: !!design,
    staleTime: 30_000,
  });
  const summary = q.data?.summary;
  const risk = q.data?.risk;
  const flagged = (summary?.rows ?? []).filter(
    (row) => row.state === "fail_cad" || row.state === "guard_band" || row.state === "at_risk",
  );

  return (
    <Panel
      title="Points by class of rule"
      description="General, Safety and Performance rules, charged per wheel and per car."
      actions={
        <ProvenanceBadge
          value="estimated"
          title="CAD-nominal values with a declared tool error and process spread. Not a measured pass."
        />
      }
      bodyClassName="overflow-y-auto"
    >
      <div className="space-y-4 p-4">
        {!design ? (
          <p className="text-sm text-muted-foreground">
            Import a car in Design Studio to see its rules by class.
          </p>
        ) : q.isError ? (
          <div role="alert" className="text-sm">
            Could not load the class view: {q.error.message}{" "}
            <Button variant="link" onClick={() => void q.refetch()}>
              Retry
            </Button>
          </div>
        ) : !summary ? (
          <Skeleton className="h-64" />
        ) : (
          <>
            <Eligibility summary={summary} />
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <Metric
                label="Points lost in CAD"
                value={fmt(summary.failing_points, 1)}
                unit={`of ${summary.allocation_points}`}
                tone={summary.failing_points > 0 ? "danger" : "ok"}
                hint={`${fmt(summary.failing_points_if_rectified, 1)} if safety faults are fixed`}
              />
              <Metric
                label="Exposed to tool error"
                value={fmt(summary.exposed_points, 1)}
                unit="pts"
                tone={summary.exposed_points > 0 ? "risk" : "default"}
                hint="inside the guard band or within 1 mm"
              />
              <Metric
                label="Every car legal"
                value={risk ? `${fmtPct(risk.team_legal_probability, 1)}%` : "—"}
                hint={risk ? `at σ ${risk.sigma_mm} mm, modelled rules only` : "no measurable rule"}
              />
              <Metric
                label="Car keeps award eligibility"
                value={risk ? `${fmtPct(risk.car_performance_compliant_probability, 1)}%` : "—"}
                hint={
                  risk ? `${fmt(risk.expected_points, 2)} pts expected loss` : "no measurable rule"
                }
              />
            </div>
            <div className="grid gap-x-8 gap-y-2 md:grid-cols-2">
              <NumberField
                id="class-guard"
                label="Tool error (guard band)"
                unit="mm"
                value={guard}
                onChange={setGuard}
                min={0}
                max={5}
                step={0.01}
              />
              <NumberField
                id="class-sigma"
                label="Process σ"
                unit="mm"
                value={sigma}
                onChange={setSigma}
                min={0.001}
                max={1}
                step={0.005}
              />
            </div>
            <SegmentedControl
              label="Cars judged"
              value={cars}
              onChange={setCars}
              options={CAR_OPTIONS}
            />
            <DataTable
              data={summary.classes}
              columns={TOTAL_COLUMNS}
              label="Points by rule class"
            />
            <DataTable
              data={flagged}
              columns={ROW_COLUMNS}
              label="Rules failing or exposed"
              empty="No measured rule fails or sits inside the tool error."
            />
            <details className="text-2xs text-muted-foreground">
              <summary className="cursor-pointer hover:text-foreground">Assumptions</summary>
              <ul className="mt-1 list-disc space-y-1 pl-4">
                {[...summary.assumptions, ...(risk?.assumptions ?? [])].map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </details>
          </>
        )}
      </div>
    </Panel>
  );
}
