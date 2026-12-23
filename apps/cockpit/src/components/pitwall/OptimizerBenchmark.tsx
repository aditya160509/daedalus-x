"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ToolboxComponent } from "echarts/components";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Panel,
  ProvenanceBadge,
  NumberField,
  SegmentedControl,
  Skeleton,
} from "@/components/ui/primitives";
import { Field, selectClass } from "@/components/ui/field";
import { Fold, Notes } from "@/components/ui/fold";
import { Stat } from "@/components/ui/stat";
import { fmtCm2 } from "@/lib/format";
import { AdvancedFields } from "@/components/ui/advanced-fields";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { SERIES_CYCLE } from "@/lib/colormap";
import { cancelJob } from "@/lib/api/jobs";
import {
  getOracleBenchmark,
  listOracleBenchmarks,
  submitOracleBenchmark,
  type OracleBenchmarkResult,
} from "@/lib/api/oracle";

echarts.use([ToolboxComponent]);
const METRICS = [
  { value: "regret", label: "Gap to the best answer" },
  { value: "best", label: "Best drag area" },
] as const;
type Metric = (typeof METRICS)[number]["value"];
const live = (state: string) => state === "queued" || state === "running";
type Method = OracleBenchmarkResult["methods"][number];
type Evaluation = OracleBenchmarkResult["evaluations"][number];
const METHOD_COLUMNS: DataColumn<Method>[] = [
  { accessorKey: "label", header: "Method" },
  {
    id: "mean",
    accessorFn: (row) => row.mean_cda_m2.at(-1)! * 10000,
    header: "Final average, cm²",
    meta: { numeric: true },
    cell: (context) => Number(context.getValue()).toFixed(3),
  },
  {
    id: "interval",
    header: "95% range, cm²",
    meta: { numeric: true },
    cell: ({ row }) =>
      `${(row.original.lower_cda_m2.at(-1)! * 10000).toFixed(3)}–${(row.original.upper_cda_m2.at(-1)! * 10000).toFixed(3)}`,
  },
];
const EVALUATION_COLUMNS: DataColumn<Evaluation>[] = [
  { accessorKey: "method", header: "Method" },
  { accessorKey: "seed", header: "Repeat", meta: { numeric: true } },
  { accessorKey: "index", header: "Try", meta: { numeric: true } },
  {
    accessorKey: "cda_m2",
    header: "Drag area, cm²",
    meta: { numeric: true },
    cell: (context) => (Number(context.getValue()) * 10000).toFixed(3),
  },
  { accessorKey: "reason", header: "Why chosen" },
];

function BenchmarkPlot({ result, metric }: { result: OracleBenchmarkResult; metric: Metric }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      textStyle: { fontFamily: t.mono, color: t.muted },
      grid: { left: 52, right: 16, top: 72, bottom: 40 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (value: unknown) =>
          typeof value === "number" ? `${value.toFixed(3)} cm²` : "—",
      },
      legend: {
        top: 4,
        left: 12,
        right: 45,
        data: result.methods.map((m) => m.label),
        textStyle: { color: t.text2, fontSize: 12 },
      },
      toolbox: {
        feature: { saveAsImage: { type: "png", name: `oracle-${result.job_id}-${metric}` } },
      },
      xAxis: {
        type: "category",
        ...chartAxis(t),
        data: Array.from({ length: result.spec.budget }, (_, i) => i + 1),
        name: "Tries",
        nameLocation: "middle",
        nameGap: 28,
      },
      yAxis: {
        type: "value",
        ...chartAxis(t),
        scale: true,
        name: metric === "regret" ? "Gap, cm²" : "Best drag area, cm²",
      },
      series: result.methods.flatMap((method, index) => {
        const color = SERIES_CYCLE[index % SERIES_CYCLE.length];
        const mean = metric === "regret" ? method.mean_regret_m2 : method.mean_cda_m2;
        const lower = metric === "regret" ? method.lower_regret_m2 : method.lower_cda_m2;
        const upper = metric === "regret" ? method.upper_regret_m2 : method.upper_cda_m2;
        return [
          {
            type: "line",
            name: `${method.label} lower`,
            data: lower.map((x) => x * 10000),
            stack: method.id,
            symbol: "none",
            lineStyle: { opacity: 0 },
            areaStyle: { opacity: 0 },
            tooltip: { show: false },
            silent: true,
            step: "end",
          },
          {
            type: "line",
            name: `${method.label} 95% CI`,
            data: upper.map((x, i) => (x - lower[i]) * 10000),
            stack: method.id,
            symbol: "none",
            lineStyle: { opacity: 0 },
            areaStyle: { color, opacity: 0.1 },
            tooltip: { show: false },
            silent: true,
            step: "end",
          },
          {
            type: "line",
            name: method.label,
            data: mean.map((x) => x * 10000),
            symbol: "none",
            lineStyle: {
              color,
              width: index === 0 ? 2.5 : 1.5,
              type: index === 0 ? "solid" : "dashed",
            },
            itemStyle: { color },
            step: "end",
          },
        ];
      }),
    };
  }, [result, metric]);
  return (
    <div
      ref={host}
      className="h-80 w-full min-w-0 sm:h-96"
      role="img"
      aria-label="Search methods compared at equal tries, with 95 percent bands"
    />
  );
}

export function OptimizerBenchmark() {
  const cache = useQueryClient();
  const [selected, setSelected] = useState("");
  const [metric, setMetric] = useState<Metric>("regret");
  const [spec, setSpec] = useState({ budget: 20, n_init: 8, seeds: 10, seed: 7 });
  const studies = useQuery({
    queryKey: ["oracle-benchmarks"],
    queryFn: listOracleBenchmarks,
    refetchInterval: (q) => (q.state.data?.some((j) => live(j.state)) ? 2000 : false),
  });
  const id = selected || studies.data?.[0]?.id || "";
  const detail = useQuery({
    queryKey: ["oracle-benchmark", id],
    queryFn: () => getOracleBenchmark(id),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data && live(q.state.data.job.state) ? 2000 : false),
  });
  const create = useMutation({
    mutationFn: submitOracleBenchmark,
    onSuccess: (answer) => {
      setSelected(answer.job.id);
      void cache.invalidateQueries({ queryKey: ["oracle-benchmarks"] });
      void cache.invalidateQueries({ queryKey: ["evidence"] });
    },
  });
  const cancel = useMutation({
    mutationFn: cancelJob,
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: ["oracle-benchmarks"] });
      void cache.invalidateQueries({ queryKey: ["oracle-benchmark", id] });
    },
  });
  const active = studies.data?.some((job) => live(job.state));
  const valid =
    Number.isInteger(spec.budget) &&
    spec.budget >= 8 &&
    spec.budget <= 32 &&
    Number.isInteger(spec.n_init) &&
    spec.n_init >= 4 &&
    spec.n_init <= 12 &&
    spec.n_init < spec.budget &&
    Number.isInteger(spec.seeds) &&
    spec.seeds >= 10 &&
    spec.seeds <= 20 &&
    Number.isInteger(spec.seed) &&
    spec.seed >= 0 &&
    spec.seed <= 2147483647;
  const result = detail.data?.result;
  const best = result?.methods.toSorted(
    (a, b) => a.mean_regret_m2.at(-1)! - b.mean_regret_m2.at(-1)!,
  )[0];
  const errors = [studies.error, detail.error, create.error, cancel.error].flatMap((error) =>
    error ? [error.message] : [],
  );
  return (
    <Panel
      title="Is our optimiser any good?"
      description="Six search methods get the same number of tries on a made-up drag function whose best answer is known. It says nothing about the real car."
      actions={<ProvenanceBadge value="synthetic" />}
      bodyClassName="space-y-6 p-4 pt-3"
    >
      <div className="flex flex-wrap items-end gap-3">
        {!!studies.data?.length && (
          <Field label="Comparison" className="w-64">
            <select
              value={id}
              onChange={(e) => setSelected(e.target.value)}
              className={selectClass}
            >
              {studies.data.map((job) => (
                <option value={job.id} key={job.id}>
                  {new Date(job.created_at).toLocaleDateString("en-GB")}, {job.state}
                </option>
              ))}
            </select>
          </Field>
        )}
        <Button
          variant="secondary"
          disabled={!valid || create.isPending || active || studies.isPending || studies.isError}
          onClick={() => create.mutate(spec)}
        >
          {create.isPending ? "Queueing…" : "New comparison"}
        </Button>
        {detail.data && live(detail.data.job.state) && (
          <Button variant="ghost" disabled={cancel.isPending} onClick={() => cancel.mutate(id)}>
            Cancel
          </Button>
        )}
      </div>
      {errors.map((message) => (
        <p role="alert" className="text-sm text-destructive" key={message}>
          {message}
        </p>
      ))}
      {studies.isPending || (detail.isFetching && !detail.data) ? (
        <Skeleton className="h-64" />
      ) : !id ? (
        <p className="text-sm text-muted-foreground">
          No comparison yet. Start one; it runs in the job queue.
        </p>
      ) : (
        detail.data && (
          <>
            {live(detail.data.job.state) && (
              <p role="status" className="text-sm">
                {detail.data.job.state === "queued" ? "Waiting in the job queue." : "Running now."}{" "}
                <span className="text-muted-foreground">
                  {detail.data.job.state === "queued"
                    ? "Start the worker to run it. The result appears here."
                    : "The result appears here when it finishes."}
                </span>
              </p>
            )}
            {detail.data.job.error && (
              <p role="alert" className="text-sm text-destructive">
                {detail.data.job.error}
              </p>
            )}
            {result && best && (
              <>
                <Stat
                  label={`Closest to the best answer after ${result.spec.budget} tries`}
                  value={best.label}
                  hint={`${fmtCm2(best.mean_regret_m2.at(-1), 3)} cm² away on average, over ${result.spec.seeds} repeats`}
                />
                <div className="space-y-3">
                  <SegmentedControl
                    options={METRICS}
                    value={metric}
                    onChange={setMetric}
                    label="Show"
                  />
                  <BenchmarkPlot result={result} metric={metric} />
                </div>
                <Fold title="Final values">
                  <DataTable
                    data={result.methods}
                    columns={METHOD_COLUMNS}
                    label="Final average and 95% range of each method"
                  />
                </Fold>
                <Fold title="Every try, latest 200">
                  <DataTable
                    data={result.evaluations.slice(-200)}
                    columns={EVALUATION_COLUMNS}
                    label="Latest 200 tries"
                  />
                </Fold>
                <Notes
                  items={[
                    "Lower is better. Shading is the 95% range of the average, not of single runs.",
                    ...result.assumptions,
                  ]}
                />
              </>
            )}
            <Fold title="Record">
              <div className="space-y-3 text-xs">
                <a
                  href={`/api/v1/oracle/benchmarks/${encodeURIComponent(id)}`}
                  download={`optimiser-comparison-${id}.json`}
                  className={buttonVariants({ variant: "secondary", size: "sm" })}
                >
                  Download the full record
                </a>
                <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-[auto_minmax(0,1fr)]">
                  <dt className="text-muted-foreground">Plan saved before running</dt>
                  <dd className="break-all">{detail.data.protocol_id}</dd>
                  {Object.entries(detail.data.protocol.implementation).map(([key, value]) => (
                    <div key={key} className="contents">
                      <dt className="text-muted-foreground">{key.replaceAll("_", " ")}</dt>
                      <dd className="break-all">{value}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </Fold>
          </>
        )
      )}
      <AdvancedFields
        title="Settings for a new comparison"
        invalidCount={valid ? 0 : 1}
        disabled={create.isPending}
      >
        <div className="grid gap-3 md:grid-cols-2">
          <NumberField
            id="bench-budget"
            label="Tries per method"
            unit="tries"
            min={8}
            max={32}
            step={1}
            value={spec.budget}
            onChange={(budget) => setSpec((s) => ({ ...s, budget }))}
          />
          <NumberField
            id="bench-init"
            label="First tries, spread out"
            unit="tries"
            min={4}
            max={12}
            step={1}
            value={spec.n_init}
            onChange={(n_init) => setSpec((s) => ({ ...s, n_init }))}
          />
          <NumberField
            id="bench-seeds"
            label="Repeats"
            unit="runs"
            min={10}
            max={20}
            step={1}
            value={spec.seeds}
            onChange={(seeds) => setSpec((s) => ({ ...s, seeds }))}
          />
          <NumberField
            id="bench-seed"
            label="First seed"
            unit=""
            min={0}
            max={2147483647}
            step={1}
            value={spec.seed}
            onChange={(seed) => setSpec((s) => ({ ...s, seed }))}
          />
        </div>
        {!valid && (
          <p role="alert" className="text-xs text-destructive">
            Use whole numbers in range, with fewer first tries than total tries.
          </p>
        )}
      </AdvancedFields>
    </Panel>
  );
}
