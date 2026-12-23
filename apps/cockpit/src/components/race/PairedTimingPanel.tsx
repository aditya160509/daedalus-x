"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { ScatterChart } from "echarts/charts";
import { ToolboxComponent } from "echarts/components";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AdvancedFields } from "@/components/ui/advanced-fields";
import { Fold, Notes } from "@/components/ui/fold";
import { NumberField, Panel } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { analyzePairedTimings, type PairedTimingResult } from "@/lib/api/analysis";

echarts.use([ScatterChart, ToolboxComponent]);
type Row = PairedTimingResult["rows"][number];
const columns: DataColumn<Row>[] = [
  { accessorKey: "pair_id", header: "Pair" },
  { accessorKey: "baseline_s", header: "Old, s", meta: { numeric: true } },
  { accessorKey: "candidate_s", header: "New, s", meta: { numeric: true } },
  {
    accessorKey: "difference_ms",
    header: "New minus old, ms",
    meta: { numeric: true },
    cell: (c) => Number(c.getValue()).toFixed(1),
  },
];

function DifferencePlot({ data }: { data: PairedTimingResult }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      grid: { left: 44, right: 12, top: 34, bottom: 40 },
      toolbox: { feature: { saveAsImage: { type: "png", name: "paired-timing-differences" } } },
      tooltip: {
        ...chartTooltip(t),
        trigger: "item",
        valueFormatter: (v: unknown) => `${Number(v).toFixed(1)} ms`,
      },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        name: "Pair",
        nameLocation: "middle",
        nameGap: 26,
        minInterval: 1,
      },
      yAxis: { type: "value", ...chartAxis(t), name: "New minus old, ms", scale: true },
      series: [
        {
          type: "scatter",
          name: "Paired difference",
          symbolSize: 7,
          dimensions: ["Pair row", "Difference (ms)"],
          encode: { x: 0, y: 1, tooltip: [1] },
          data: data.rows.map((r, i) => [i + 1, r.difference_ms]),
          itemStyle: { color: t.brand },
          markLine: {
            symbol: "none",
            data: [
              { yAxis: 0, name: "No change" },
              { yAxis: data.mean_difference_ms, name: "Average" },
            ],
            label: { position: "insideEndTop", formatter: "{b}", color: t.muted },
          },
          markArea: {
            silent: true,
            itemStyle: { color: t.brand, opacity: 0.12 },
            data: [[{ yAxis: data.ci_ms[0] }, { yAxis: data.ci_ms[1] }]],
          },
        },
      ],
    };
  }, [data]);
  return (
    <div
      ref={host}
      className="h-64 w-full"
      role="img"
      aria-label="Difference of each pair, with the range of the average shaded"
    />
  );
}

function download(data: PairedTimingResult) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "paired-timing-analysis.json";
  anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function PairedTimingPanel() {
  const [csv, setCsv] = useState("");
  const [source, setSource] = useState("");
  const [basis, setBasis] = useState("");
  const [pairs, setPairs] = useState(20);
  const [alpha, setAlpha] = useState(0.05);
  const [power, setPower] = useState(0.8);
  const [effect, setEffect] = useState(0);
  const comparison = useMutation({ mutationFn: analyzePairedTimings });
  const invalid =
    !csv.trim() ||
    !source.trim() ||
    basis.trim().length < 5 ||
    ![pairs, alpha, power, effect].every(Number.isFinite) ||
    !Number.isInteger(pairs) ||
    pairs < 3 ||
    pairs > 1000 ||
    alpha < 0.001 ||
    alpha > 0.1 ||
    power < 0.5 ||
    power > 0.99 ||
    effect < 0 ||
    effect > 10_000;
  return (
    <Panel
      title="Is the new car really faster?"
      description="Compares the old and new car run by run. Every row counts; none is thrown away."
      bodyClassName="grid gap-x-10 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(260px,340px)_minmax(0,1fr)]"
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (!invalid)
            comparison.mutate({
              csv_text: csv,
              source_label: source.trim(),
              pairing_basis: basis.trim(),
              planned_pairs: pairs,
              alpha,
              target_power: power,
              meaningful_effect_ms: effect > 0 ? effect : null,
            });
        }}
      >
        <fieldset disabled={comparison.isPending} className="space-y-3 disabled:opacity-60">
          <label htmlFor="paired-source" className="grid gap-1.5 text-xs text-text-2">
            Session or file name
            <Input
              id="paired-source"
              value={source}
              maxLength={150}
              onChange={(e) => {
                setSource(e.target.value);
                comparison.reset();
              }}
              required
            />
          </label>
          <label htmlFor="paired-basis" className="grid gap-1.5 text-xs text-text-2">
            How you paired the runs
            <Input
              id="paired-basis"
              value={basis}
              minLength={5}
              maxLength={1000}
              onChange={(e) => {
                setBasis(e.target.value);
                comparison.reset();
              }}
              required
            />
          </label>
          <label className="grid gap-1.5 text-xs text-text-2">
            The runs, in seconds
            <textarea
              value={csv}
              maxLength={64000}
              onChange={(e) => {
                setCsv(e.target.value);
                comparison.reset();
              }}
              rows={7}
              placeholder={"pair_id,baseline_s,candidate_s\n1,1.082,1.074"}
              className="w-full rounded-lg bg-input p-3 text-sm text-foreground placeholder:text-text-3 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              aria-describedby="paired-csv-help"
              required
            />
          </label>
          <p id="paired-csv-help" className="text-xs text-text-3">
            First line exactly pair_id,baseline_s,candidate_s. Old car is the baseline.
          </p>
          <div className="space-y-3">
            <NumberField
              id="paired-planned"
              label="Pairs you could run"
              unit="pairs"
              value={pairs}
              min={3}
              max={1000}
              step={1}
              onChange={(v) => {
                setPairs(v);
                comparison.reset();
              }}
            />
            <NumberField
              id="paired-effect"
              label="Gap that matters"
              unit="ms"
              value={effect}
              min={0}
              max={10_000}
              step={1}
              onChange={(v) => {
                setEffect(v);
                comparison.reset();
              }}
            />
          </div>
          <AdvancedFields
            invalidCount={
              [
                alpha < 0.001 || alpha > 0.1 || !Number.isFinite(alpha),
                power < 0.5 || power > 0.99 || !Number.isFinite(power),
              ].filter(Boolean).length
            }
          >
            <div className="space-y-3">
              <NumberField
                id="paired-alpha"
                label="False alarm rate"
                unit=""
                value={alpha}
                min={0.001}
                max={0.1}
                step={0.005}
                onChange={(v) => {
                  setAlpha(v);
                  comparison.reset();
                }}
              />
              <NumberField
                id="paired-power"
                label="Chance to spot it"
                unit=""
                value={power}
                min={0.5}
                max={0.99}
                step={0.01}
                onChange={(v) => {
                  setPower(v);
                  comparison.reset();
                }}
              />
            </div>
          </AdvancedFields>
          <Button type="submit" disabled={invalid}>
            {comparison.isPending ? "Working…" : "Compare and save"}
          </Button>
        </fieldset>
      </form>
      <div className="min-w-0">
        {comparison.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {comparison.error.message}
          </p>
        ) : comparison.data ? (
          <PairedResult data={comparison.data} />
        ) : (
          <div className="space-y-1.5">
            <p className="text-[0.9375rem]">Paste at least three pairs of runs.</p>
            <p className="text-xs text-muted-foreground">
              Decide the pairs before you race, keep conditions the same, and swap which car goes
              first.
            </p>
          </div>
        )}
      </div>
    </Panel>
  );
}

function PairedResult({ data }: { data: PairedTimingResult }) {
  const [low, high] = data.ci_ms;
  const clear = low > 0 || high < 0;
  const faster = data.mean_difference_ms < 0;
  return (
    <section className="space-y-7" aria-label="Result">
      <Stat
        size="lg"
        label={
          clear
            ? `The new car is ${faster ? "faster" : "slower"} by about`
            : "Cannot tell them apart yet"
        }
        value={Math.abs(data.mean_difference_ms).toFixed(1)}
        unit="ms"
        tone={clear ? (faster ? "ok" : "danger") : "risk"}
        hint={`New minus old is between ${low.toFixed(1)} and ${high.toFixed(1)} ms, with ${(100 * (1 - data.alpha)).toFixed(0)}% confidence, from ${data.pairs} pairs`}
      />
      <DifferencePlot data={data} />
      <StatRow>
        <Stat
          label={`Smallest gap ${data.planned_pairs} pairs could show`}
          value={data.minimum_detectable_ms.toFixed(1)}
          unit="ms"
        />
        <Stat
          label="Pairs needed"
          value={data.required_pairs ?? "—"}
          hint={
            data.required_pairs != null
              ? `To show a ${data.meaningful_effect_ms} ms gap`
              : data.required_pairs_status === "not_requested"
                ? "Enter the gap that matters to you"
                : data.required_pairs_status
          }
        />
      </StatRow>
      <Fold title={`All ${data.pairs} pairs`}>
        <DataTable data={data.rows} columns={columns} label="Every pair" />
      </Fold>
      <Notes
        title="How this was worked out"
        items={[`Paired t-test, p = ${data.p_two_sided.toPrecision(2)}.`, ...data.assumptions]}
      />
      <Button variant="secondary" size="sm" onClick={() => download(data)}>
        Download the record
      </Button>
    </section>
  );
}
