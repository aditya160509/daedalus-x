"use client";

import { Copy, Factory } from "@phosphor-icons/react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Fold } from "@/components/ui/fold";
import { EmptyState, Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { getFactoryPlan, getFactoryReport, type FactoryRow } from "@/lib/api/factory";
import { variableName } from "@/lib/names";

const signed = (value: number | null | undefined, digits: number) =>
  value === null || value === undefined ? "-" : `${value > 0 ? "+" : ""}${value.toFixed(digits)}`;

const columns: DataColumn<FactoryRow>[] = [
  { accessorKey: "name", header: "Version" },
  {
    id: "drag",
    accessorFn: (row) => row.cda_m2 ?? undefined,
    header: "Drag area, cm²",
    meta: { numeric: true },
    cell: (c) => {
      const { cda_m2 } = c.row.original;
      return cda_m2 === null ? "-" : (cda_m2 * 1e4).toFixed(2);
    },
  },
  {
    id: "change",
    accessorFn: (row) => row.change ?? undefined,
    header: "Change, %",
    meta: { numeric: true },
    cell: (c) => {
      const { change } = c.row.original;
      return signed(change === null ? null : change * 100, 1);
    },
  },
  {
    id: "ms",
    accessorFn: (row) => row.saves_ms,
    header: "Saves, ms",
    meta: { numeric: true },
    cell: (c) => signed(c.row.original.saves_ms, 1),
  },
  { accessorKey: "verdict", header: "Result" },
  {
    accessorKey: "acceptance",
    header: "Sign-off",
    cell: (c) =>
      ({ accepted: "Accepted", pending_review: "Waiting for you", rejected: "Rejected" })[
        String(c.getValue())
      ] ?? "Not solved",
  },
  {
    id: "shape",
    header: "Shape change",
    enableSorting: false,
    cell: (c) =>
      c.row.original.problems.join("; ") ||
      Object.entries(c.row.original.knobs)
        .map(([name, value]) => `${variableName(name).toLowerCase()} ${signed(value, 1)}`)
        .join(", "),
  },
];

/** The next batch: what picks it, and the one command that starts it on GitHub. */
function NextBatch({ baseline }: { baseline: string }) {
  const [copied, setCopied] = useState(false);
  const plan = useQuery({
    queryKey: ["factory-plan", baseline],
    queryFn: () => getFactoryPlan(baseline, 18),
    retry: false,
  });
  if (!plan.data) return plan.error && <p className="text-xs text-risk">{plan.error.message}</p>;
  const { source, accepted_runs, needed_runs, command } = plan.data;
  return (
    <Fold
      title="Next 18 versions"
      aside={
        source === "oracle"
          ? `Picked by the optimiser from ${accepted_runs} accepted runs`
          : `Evenly spread; the optimiser needs ${needed_runs - accepted_runs} more accepted runs`
      }
    >
      <pre className="max-h-40 overflow-auto rounded-lg bg-input p-3 text-xs whitespace-pre-wrap">
        {command}
      </pre>
      <Button
        size="sm"
        variant="secondary"
        className="mt-2"
        onClick={() => {
          void navigator.clipboard.writeText(command).then(() => setCopied(true));
        }}
      >
        <Copy /> {copied ? "Copied" : "Copy command"}
      </Button>
    </Fold>
  );
}

/** Morning report of the overnight design factory. It ranks; only an engineer accepts. */
export function DesignFactoryPanel({ baseline }: { baseline: string }) {
  const report = useQuery({
    queryKey: ["factory-report"],
    queryFn: getFactoryReport,
    retry: false,
  });
  const data = report.data;
  const clear = data?.variants.filter((v) => v.verdict === "less drag").length ?? 0;
  return (
    <Panel
      title="Overnight design factory"
      description="Reshapes the car, solves every legal version on GitHub at once, and ranks them. Runs count only after you accept them."
      actions={data && <ProvenanceBadge value={data.provenance} />}
      bodyClassName="space-y-6 p-4 pt-3"
    >
      {report.isPending && <div className="h-48 animate-pulse rounded-lg bg-surface-2" />}
      {report.error && (
        <EmptyState icon={<Factory />} title="No batch yet">
          {report.error.message}
        </EmptyState>
      )}
      {data && (
        <>
          <StatRow>
            <Stat
              label="Clearly less drag"
              value={clear}
              unit={`of ${data.variants.length}`}
              tone={clear > 0 ? "ok" : "default"}
            />
            <Stat
              label="Legal and meshed"
              value={data.ready}
              unit={`of ${data.variants.length}`}
              tone={data.go ? "default" : "danger"}
            />
            <Stat
              label="Mesh scatter"
              value={data.mesh_noise === null ? "-" : (data.mesh_noise * 100).toFixed(1)}
              unit="%"
              hint="Changes under twice this are too close to call"
            />
          </StatRow>
          <DataTable data={data.variants} columns={columns} label="Solved versions" />
        </>
      )}
      <NextBatch baseline={baseline} />
    </Panel>
  );
}
