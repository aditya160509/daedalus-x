"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowCounterClockwise } from "@phosphor-icons/react";
import { useMemo, useState } from "react";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { AdvancedFields } from "@/components/ui/advanced-fields";
import { Button } from "@/components/ui/button";
import { Notes } from "@/components/ui/fold";
import {
  NumberField,
  Panel,
  ProvenanceBadge,
  SegmentedControl,
  Skeleton,
} from "@/components/ui/primitives";
import { Stat } from "@/components/ui/stat";
import { getPublishedField, racingPoints, type RacingPointsRequest } from "@/lib/api/analysis";
import { fmt, fmtPct } from "@/lib/format";
import { useNominalRace } from "@/lib/nominal";
import { cn } from "@/lib/utils";

/** Deterministic samples keep the scenario stable between renders. */
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function gaussian(rand: () => number) {
  let u = 0;
  let v = 0;
  while (u === 0) u = rand();
  while (v === 0) v = rand();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

function draw(rand: () => number, mean: number, sd: number, n: number): number[] {
  return Array.from({ length: n }, () => Math.max(0.2, mean + sd * gaussian(rand)));
}

function RoundChart({ probabilities }: { probabilities: number[] }) {
  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      textStyle: { fontFamily: t.mono },
      grid: { left: 60, right: 44, top: 4, bottom: 24 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (v: unknown) => (typeof v === "number" ? `${(v * 100).toFixed(0)}%` : "—"),
      },
      xAxis: {
        type: "value",
        min: 0,
        max: 1,
        ...chartAxis(t),
        axisLabel: {
          color: t.muted,
          fontSize: 12,
          formatter: (v: number) => `${Math.round(v * 100)}%`,
        },
      },
      yAxis: {
        type: "category",
        inverse: true,
        data: probabilities.map((_, i) => `Round ${i + 1}`),
        ...chartAxis(t),
        splitLine: { show: false },
        axisLabel: { color: t.text2, fontSize: 12 },
      },
      series: [
        {
          type: "bar",
          data: probabilities,
          barWidth: 13,
          itemStyle: { color: t.brand, borderRadius: [0, 3, 3, 0] },
          label: {
            show: true,
            position: "right",
            color: t.text,
            fontSize: 12,
            formatter: (p: { value: number }) =>
              p.value > 0 && p.value < 0.01 ? "<1%" : `${Math.round(p.value * 100)}%`,
          },
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: t.lineStrong, type: "dashed" },
            label: { show: false },
            data: [{ xAxis: 0.5 }],
          },
        },
      ],
    };
  }, [probabilities]);
  return (
    <div
      ref={host}
      className="h-56 w-full"
      role="img"
      aria-label={`Knock-out win probability by round: ${probabilities
        .map((probability, i) => `round ${i + 1} ${Math.round(probability * 100)}%`)
        .join(", ")}`}
    />
  );
}

function PointsDistribution({ bins }: { bins: [number, number][] }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const probabilities = new Map(bins);
    const start = bins[0]?.[0] ?? 0;
    const end = bins.at(-1)?.[0] ?? start;
    const points = Array.from({ length: end - start + 1 }, (_, i) => start + i);
    return {
      animation: false,
      toolbox: { feature: { saveAsImage: { type: "png", name: "points-distribution" } } },
      grid: { left: 36, right: 8, top: 12, bottom: 42 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: number) => `${(100 * v).toFixed(2)}%`,
      },
      xAxis: {
        ...chartAxis(t),
        type: "category",
        name: "Total points",
        nameLocation: "middle",
        nameGap: 28,
        data: points,
      },
      yAxis: {
        ...chartAxis(t),
        type: "value",
        axisLabel: { color: t.muted, fontSize: 12, formatter: (v: number) => `${100 * v}%` },
      },
      series: [
        {
          type: "bar",
          data: points.map((point) => probabilities.get(point) ?? 0),
          itemStyle: { color: t.brand },
        },
      ],
    };
  }, [bins]);
  return (
    <div
      ref={host}
      className="h-52 w-full"
      role="img"
      aria-label="Probability by total racing points"
    />
  );
}

const FIELDS = [
  { value: "world_finals_2026", label: "World Finals 2026" },
  { value: "custom", label: "My own guess" },
] as const;
type FieldChoice = (typeof FIELDS)[number]["value"];

/** Values a person has typed; anything not typed follows the simulation or the shared defaults. */
interface Typed {
  carTime?: number;
  carSpread?: number;
  reactionMean?: number;
  reactionSd?: number;
}

const CUSTOM = { fieldMean: 1.5, fieldSd: 0.06, roundBase: 1.58, roundSd: 0.02 };

export function PointsPanel({
  baselineTime,
  baselineSpread,
}: {
  baselineTime?: number | null;
  baselineSpread?: number | null;
}) {
  const nominal = useNominalRace();
  const [typed, setTyped] = useState<Typed>({});
  const [field, setField] = useState<FieldChoice>("world_finals_2026");
  const [custom, setCustom] = useState(CUSTOM);
  const [dnfPct, setDnfPct] = useState(0);
  const [races, setRaces] = useState(2);
  const [compliant, setCompliant] = useState(true);
  const type = (key: keyof Typed) => (value: number) =>
    setTyped((now) => ({ ...now, [key]: value }));
  const guess = (key: keyof typeof CUSTOM) => (value: number) =>
    setCustom((now) => ({ ...now, [key]: value }));
  const round = (value: number) => Number(value.toFixed(3));

  const carTime = typed.carTime ?? round(baselineTime ?? nominal.data?.timeS ?? Number.NaN);
  const carSpread = typed.carSpread ?? round(baselineSpread ?? 0.035);
  const reactionMean = typed.reactionMean ?? nominal.data?.reactionMeanS ?? Number.NaN;
  const reactionSd = typed.reactionSd ?? nominal.data?.reactionSdS ?? Number.NaN;

  const request = useMemo<RacingPointsRequest>(() => {
    const rand = mulberry32(7);
    const base = {
      car_time_s: draw(rand, carTime, carSpread, 400),
      reaction_mean_s: reactionMean,
      reaction_sd_s: reactionSd,
      reaction_races: races,
      dnf_probability: dnfPct / 100,
      performance_compliant: compliant,
      seed: 0,
    };
    if (field !== "custom") return { ...base, field };
    return {
      ...base,
      other_best_total_s: draw(rand, custom.fieldMean, custom.fieldSd, 30),
      other_best_car_s: draw(rand, custom.fieldMean - 0.25, custom.fieldSd, 30),
      round_opponents_s: [0, 1, 2, 3].map((i) =>
        draw(rand, Math.max(0.25, custom.roundBase - i * 0.03), custom.roundSd, 240),
      ),
      field_source: "synthetic",
    };
  }, [carTime, carSpread, reactionMean, reactionSd, field, custom, dnfPct, races, compliant]);

  const numbers = [
    carTime,
    carSpread,
    reactionMean,
    reactionSd,
    dnfPct,
    races,
    ...Object.values(custom),
  ];
  const result = useQuery({
    queryKey: ["racing-points", request],
    queryFn: () => racingPoints(request),
    enabled: numbers.every(Number.isFinite),
    placeholderData: (previous) => previous,
    staleTime: 60_000,
  });
  const published = useQuery({
    queryKey: ["published-field"],
    queryFn: getPublishedField,
    staleTime: Infinity,
  });
  const record = published.data?.best_car_s.find((row) => row.quantile === 0)?.time_s;
  const data = result.data;
  const parts = data
    ? [
        {
          label: "Reaction races",
          value: data.reaction_points_mean,
          tone: "bg-chart-1",
          note: `usually ${fmt(data.reaction_points_p05, 0)} to ${fmt(data.reaction_points_p95, 0)}`,
        },
        { label: "Knock-out", value: data.knockout_points_mean, tone: "bg-chart-2", note: "" },
        {
          label: "Fastest car bonus",
          value: data.expected_bonus_points,
          tone: "bg-chart-5",
          note: `${fmtPct(data.fastest_car_probability)}% chance`,
        },
      ]
    : [];
  const total = Math.max(data?.expected_total_points ?? 0, 1);
  const changed = Object.keys(typed).length > 0;

  return (
    <div className="space-y-3">
      <Panel
        title="How many points would we score?"
        description="Scores this car with the India national final formulas against a chosen set of rivals, thousands of times, and averages."
        actions={
          <>
            {changed && (
              <Button size="sm" variant="ghost" onClick={() => setTyped({})}>
                <ArrowCounterClockwise /> Use the simulated car
              </Button>
            )}
            {data && <ProvenanceBadge value={data.field_source} />}
          </>
        }
        bodyClassName="grid gap-x-12 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(0,1fr)_minmax(260px,300px)]"
      >
        <div className="min-w-0 space-y-7" aria-busy={result.isFetching}>
          {result.isError ? (
            <p role="alert" className="text-sm text-destructive">
              {result.error.message}
            </p>
          ) : !data ? (
            <Skeleton className="h-64" />
          ) : (
            <>
              <Stat
                size="lg"
                label={`Against ${field === "custom" ? "your guessed field" : "World Finals 2026 rivals"}`}
                value={fmt(data.expected_total_points, 0)}
                unit="expected points"
              />
              <div className="space-y-3">
                <div className="flex h-2 gap-0.5 overflow-hidden rounded-full" aria-hidden>
                  {parts.map((part) => (
                    <div
                      key={part.label}
                      className={part.tone}
                      style={{ width: `${Math.max(0, part.value / total) * 100}%` }}
                    />
                  ))}
                </div>
                <dl className="text-sm">
                  {parts.map((part) => (
                    <div key={part.label} className="flex items-baseline gap-2.5 py-1.5">
                      <span className={cn("size-2 rounded-full", part.tone)} aria-hidden />
                      <dt>{part.label}</dt>
                      <dd className="contents">
                        <span className="text-xs text-text-3">{part.note}</span>
                        <span className="ml-auto">{fmt(part.value, 0)}</span>
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
              {field !== "custom" && published.data && (
                <p className="max-w-prose text-xs leading-relaxed text-muted-foreground">
                  Real best times of {published.data.teams} teams. {published.data.caveat}{" "}
                  <a
                    href={published.data.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-foreground underline underline-offset-4"
                  >
                    See the results
                  </a>
                  , read {new Date(published.data.date_read).toLocaleDateString("en-GB")}.
                </p>
              )}
              {record != null && carTime < record && (
                <p className="max-w-prose text-xs text-risk">
                  Our car time is quicker than the fastest car there ({record.toFixed(3)} s), so
                  these points are probably too hopeful.
                </p>
              )}
              <Notes items={data.assumptions} />
            </>
          )}
        </div>
        <div className="min-w-0 space-y-5">
          <SegmentedControl label="Rivals" value={field} onChange={setField} options={FIELDS} />
          <div className="space-y-3">
            <NumberField
              id="points-car-time"
              label="Our car time"
              unit="s"
              value={carTime}
              onChange={type("carTime")}
              min={0.5}
              max={5}
              step={0.001}
            />
            <NumberField
              id="points-car-spread"
              label="Run to run, 1σ"
              unit="s"
              value={carSpread}
              onChange={type("carSpread")}
              min={0}
              max={0.5}
              step={0.001}
            />
            <NumberField
              id="points-reaction"
              label="Reaction"
              unit="s"
              value={reactionMean}
              onChange={type("reactionMean")}
              min={0}
              max={2}
              step={0.01}
            />
            <NumberField
              id="points-reaction-sd"
              label="Reaction, 1σ"
              unit="s"
              value={reactionSd}
              onChange={type("reactionSd")}
              min={0}
              max={1}
              step={0.01}
            />
            {field === "custom" && (
              <>
                <NumberField
                  id="points-field"
                  label="Rivals' best total"
                  unit="s"
                  value={custom.fieldMean}
                  onChange={guess("fieldMean")}
                  min={0.5}
                  max={5}
                  step={0.01}
                />
                <NumberField
                  id="points-field-sd"
                  label="Rivals, 1σ"
                  unit="s"
                  value={custom.fieldSd}
                  onChange={guess("fieldSd")}
                  min={0}
                  max={0.5}
                  step={0.01}
                />
                <NumberField
                  id="points-round"
                  label="Round 1 rival"
                  unit="s"
                  value={custom.roundBase}
                  onChange={guess("roundBase")}
                  min={0.5}
                  max={5}
                  step={0.01}
                />
                <NumberField
                  id="points-round-sd"
                  label="Round rival, 1σ"
                  unit="s"
                  value={custom.roundSd}
                  onChange={guess("roundSd")}
                  min={0}
                  max={0.5}
                  step={0.01}
                />
              </>
            )}
          </div>
          <AdvancedFields>
            <div className="space-y-3">
              <NumberField
                id="points-races"
                label="Races that count"
                unit="runs"
                value={races}
                onChange={(value) => setRaces(Math.round(value))}
                min={1}
                max={4}
                step={1}
              />
              <NumberField
                id="points-dnf"
                label="Chance of not finishing"
                unit="%"
                value={dnfPct}
                onChange={setDnfPct}
                min={0}
                max={50}
                step={1}
              />
              <label className="flex items-center gap-2 text-sm text-text-2">
                <input
                  type="checkbox"
                  checked={compliant}
                  onChange={(event) => setCompliant(event.target.checked)}
                />
                Allowed the fastest car bonus
              </label>
            </div>
          </AdvancedFields>
        </div>
      </Panel>
      {data && (
        <div className="grid gap-3 xl:grid-cols-2">
          <Panel
            title="How far in the knock-out?"
            description="Chance to win each round if we reach it. Rivals get faster every round."
            bodyClassName="p-4 pt-3"
          >
            <RoundChart probabilities={data.round_win_probabilities} />
          </Panel>
          <Panel
            title="How much could the score vary?"
            description="Chance of each total. The three kinds of points are treated as independent."
            bodyClassName="p-4 pt-3"
          >
            <PointsDistribution bins={data.total_points_distribution} />
          </Panel>
        </div>
      )}
    </div>
  );
}
