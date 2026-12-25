"use client";

import { useQuery } from "@tanstack/react-query";
import { PushPin, X } from "@phosphor-icons/react";
import { useMemo, useState } from "react";
import { SliderField } from "@/components/race/SliderField";
import { Button } from "@/components/ui/button";
import {
  IconButton,
  Panel,
  ProvenanceBadge,
  SegmentedControl,
  Skeleton,
} from "@/components/ui/primitives";
import { getCfdRun, listCfdRuns } from "@/lib/api/cfd";
import {
  analyseRun,
  getNominalRace,
  type RaceSimulationRequest,
  type RunAnalysis,
} from "@/lib/api/race";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import { cn } from "@/lib/utils";
import { type LapStyle, signed } from "./format";
import { type Lane, LapTraces } from "./LapTraces";
import {
  DuelChart,
  ENERGY,
  EnergyFlow,
  ForceValue,
  TrackStrip,
  type TrackView,
  TradeOff,
} from "./OurCarCharts";

const COLOURS = ["#e8ecef", "#2dd4bf", "#ff9f43", "#b18cff"];
const MAX_VERSIONS = 4;
const TRACK_VIEWS = [
  { value: "owner", label: "Fastest" },
  { value: "speed", label: "Speed" },
  { value: "value", label: "Force value" },
] as const;
const metres = (m: number) => `${m} m`;

/** Changes to the car: grams, and per cent of drag, friction and thrust */
interface Idea {
  name: string;
  mass: number;
  drag: number;
  friction: number;
  thrust: number;
}
const IDEAS: Idea[] = [
  { name: "5 % less drag", mass: 0, drag: -5, friction: 0, thrust: 0 },
  { name: "2 g lighter", mass: -2, drag: 0, friction: 0, thrust: 0 },
  { name: "Down to 50 g", mass: -5, drag: 0, friction: 0, thrust: 0 },
  { name: "Half the rolling friction", mass: 0, drag: 0, friction: -50, thrust: 0 },
];
const PART_NAMES: Record<string, string> = {
  wheels: "Wheels",
  body: "Body",
  front_wing: "Nose and front wing",
  rear_wing: "Rear wing",
};

const apply = (race: RaceSimulationRequest, idea: Idea): RaceSimulationRequest => ({
  ...race,
  mass_kg: race.mass_kg + idea.mass / 1000,
  cda_m2: race.cda_m2 * (1 + idea.drag / 100),
  crr: race.crr * (1 + idea.friction / 100),
  thrust: { ...race.thrust, force_n: race.thrust.force_n.map((f) => f * (1 + idea.thrust / 100)) },
});

/** Each part's share of the drag in our newest finished airflow run */
function usePartShares() {
  const runs = useQuery({ queryKey: ["cfd-runs"], queryFn: listCfdRuns, staleTime: 60_000 });
  const id = runs.data?.find((r) => r.state === "succeeded")?.run_id;
  const run = useQuery({
    queryKey: ["cfd-run", id],
    queryFn: () => getCfdRun(id ?? ""),
    enabled: id != null,
    staleTime: Infinity,
  });
  return useMemo(() => {
    const result = run.data?.result;
    if (!result) return { shares: {}, source: null };
    const drag = Object.entries(result.forces_n).map(
      ([k, f]) => [k, Math.max(0, f.drag_x)] as const,
    );
    const total = drag.reduce((sum, [, d]) => sum + d, 0);
    return {
      shares: Object.fromEntries(drag.map(([k, d]) => [k, total ? d / total : 0])),
      source: { id: id ?? "", accepted: result.acceptance === "accepted" },
    };
  }, [run.data, id]);
}

/**
 * One run of our car taken apart like an F1 lap. `race` comes from the Race page's inputs; on its own
 * it uses the car every other page starts from.
 */
export function OurCar({ race }: { race?: RaceSimulationRequest }) {
  const nominal = useQuery({
    queryKey: ["race-nominal"],
    queryFn: getNominalRace,
    enabled: !race,
    staleTime: Infinity,
  });
  const base = useMemo<RaceSimulationRequest | null>(() => {
    if (race) return race;
    const r = nominal.data?.race;
    return r
      ? {
          model: "M2",
          ...r,
          thrust: { ...r.thrust, provenance: "estimated" },
          input_provenance: "estimated",
        }
      : null;
  }, [race, nominal.data]);
  const [idea, setIdea] = useState<Idea>(IDEAS[0]);
  const [pinned, setPinned] = useState<Idea[]>([]);
  const { shares, source } = usePartShares();
  const live = useDebouncedValue(idea, 200);
  const versions = useMemo(
    () =>
      base
        ? [
            { name: "Garuda now", race: base },
            ...[live, ...pinned].map((i) => ({ name: i.name, race: apply(base, i) })),
          ]
        : [],
    [base, live, pinned],
  );
  const query = useQuery({
    queryKey: ["run-analysis", versions, shares],
    queryFn: () => analyseRun(versions, shares),
    enabled: versions.length > 0,
    staleTime: Infinity,
    placeholderData: (previous) => previous,
  });
  const data = query.data;
  const styles = useMemo<LapStyle[]>(
    () => (data?.runs ?? []).map((r, i) => ({ label: r.name, colour: COLOURS[i], dashed: false })),
    [data],
  );
  const change = (key: keyof Omit<Idea, "name">) => (value: number) =>
    setIdea((old) => ({ ...old, name: "My idea", [key]: value }));

  if (nominal.error || query.error)
    return (
      <p role="alert" className="text-sm text-destructive">
        {(nominal.error ?? query.error)?.message}
      </p>
    );
  if (!data) return <Skeleton className="h-[70dvh]" />;
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-stretch gap-2">
        {data.runs.map((run, i) => (
          <div key={i} className="flex items-center gap-3 rounded-panel bg-card py-2 pr-3 pl-3">
            <span className="h-9 w-1 rounded-full" style={{ background: COLOURS[i] }} />
            <div className="min-w-28">
              <div className="text-xs text-muted-foreground">{run.name}</div>
              <div className="figure text-xl font-semibold tabular">
                {run.time_s.toFixed(3)}
                <span className="ml-1 text-xs font-normal text-muted-foreground">s</span>
              </div>
            </div>
            {i > 0 && (
              <span
                className={cn(
                  "text-sm tabular",
                  run.gap_ms.at(-1)! < 0 ? "text-ok" : "text-destructive",
                )}
              >
                {signed(run.gap_ms.at(-1) ?? 0, 1)} ms
              </span>
            )}
            {i > 1 && (
              <IconButton
                aria-label={`Remove ${run.name}`}
                onClick={() => setPinned((all) => all.filter((_, k) => k !== i - 2))}
              >
                <X />
              </IconButton>
            )}
          </div>
        ))}
      </div>
      <Panel
        title="Try an idea"
        actions={
          <Button
            size="sm"
            variant="secondary"
            disabled={pinned.length >= MAX_VERSIONS - 2}
            onClick={() => setPinned((all) => [idea, ...all])}
          >
            <PushPin /> Keep to compare
          </Button>
        }
        bodyClassName="grid gap-4 px-4 pb-4"
      >
        <div className="flex flex-wrap gap-2">
          {IDEAS.map((i) => (
            <Button
              key={i.name}
              size="sm"
              variant={idea.name === i.name ? "default" : "secondary"}
              onClick={() => setIdea(i)}
            >
              {i.name}
            </Button>
          ))}
        </div>
        <div className="grid gap-x-6 gap-y-3 sm:grid-cols-2 xl:grid-cols-4">
          <SliderField
            id="idea-mass"
            label="Mass"
            unit="g"
            value={idea.mass}
            min={-5}
            max={10}
            step={0.1}
            onChange={change("mass")}
          />
          <SliderField
            id="idea-drag"
            label="Drag"
            unit="%"
            value={idea.drag}
            min={-40}
            max={40}
            step={1}
            onChange={change("drag")}
          />
          <SliderField
            id="idea-friction"
            label="Rolling friction"
            unit="%"
            value={idea.friction}
            min={-80}
            max={80}
            step={5}
            onChange={change("friction")}
          />
          <SliderField
            id="idea-thrust"
            label="Thrust"
            unit="%"
            value={idea.thrust}
            min={-10}
            max={10}
            step={0.5}
            onChange={change("thrust")}
          />
        </div>
      </Panel>
      <Views data={data} styles={styles} source={source} />
    </div>
  );
}

function Views({
  data,
  styles,
  source,
}: {
  data: RunAnalysis;
  styles: LapStyle[];
  source: { id: string; accepted: boolean } | null;
}) {
  const [cursor, setCursor] = useState<number | null>(null);
  const [view, setView] = useState<TrackView>("owner");
  const lanes = useMemo<Lane[]>(() => {
    const read = (k: "speed" | "gap_ms" | "accel_g" | "thrust" | "drag" | "power") =>
      data.runs.map((r) => r[k]);
    return [
      { title: "Speed, km/h", grow: 3, lines: read("speed") },
      { title: "Gap to Garuda now, ms (up is slower)", grow: 1.8, lines: read("gap_ms") },
      { title: "Acceleration, g", grow: 1.5, lines: read("accel_g") },
      { title: "Thrust, N", grow: 1.2, lines: read("thrust") },
      { title: "Air drag, N", grow: 1.5, lines: read("drag") },
      { title: "Power from the gas, W", grow: 1.2, lines: read("power") },
    ];
  }, [data]);
  const marks = useMemo(
    () => data.runs[0].phases.slice(1).map((p) => ({ at: p.from_m, name: p.name.toLowerCase() })),
    [data],
  );
  const best = Math.max(...data.exchange.map((e) => Math.abs(e.ms)));
  const worst = Math.max(1, ...data.parts.map((p) => p.ms));
  return (
    <>
      <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        <Panel
          title="Run traces"
          description="Every version over the same metres of track. Drag to zoom, double-click to zoom out."
          actions={<ProvenanceBadge value={data.provenance} />}
          bodyClassName="flex-1 p-2"
        >
          <div className="h-[63rem]">
            <LapTraces
              x={data.s}
              lanes={lanes}
              marks={marks}
              styles={styles}
              label={`Speed, gap, acceleration and forces of ${styles.map((s) => s.label).join(", ")} along the track`}
              formatX={metres}
              onCursor={setCursor}
            />
          </div>
        </Panel>
        <div className="grid content-start gap-3">
          <Panel
            title="Our track"
            actions={
              <SegmentedControl
                label="Colour by"
                options={TRACK_VIEWS}
                value={view}
                onChange={setView}
              />
            }
            bodyClassName="px-3 pb-2"
          >
            <TrackStrip data={data} styles={styles} view={view} index={cursor} />
          </Panel>
          <Panel
            title={cursor == null ? "Run in numbers" : `At ${data.s[cursor].toFixed(2)} m`}
            bodyClassName="px-4 pb-4"
          >
            <Numbers data={data} styles={styles} at={cursor} />
          </Panel>
          {data.duel.map((d, i) => (
            <Panel
              key={i}
              title={`Will “${d.name}” win?`}
              description="Two thousand simulated pairs of runs. It assumes canisters differ by 2 % from shot to shot, so a truly faster car still loses some races."
              bodyClassName="px-4 pb-4"
            >
              <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1 pb-2">
                <span
                  className="figure text-3xl font-semibold"
                  style={{ color: styles[i + 1]?.colour }}
                >
                  {d.wins_pct.toFixed(0)}
                  <span className="text-sm font-normal text-muted-foreground">
                    {" "}
                    % of single races
                  </span>
                </span>
                <span className="text-sm text-muted-foreground">
                  {d.runs_to_prove == null
                    ? "too close to ever tell apart"
                    : `${d.runs_to_prove} timed runs of each car to prove it`}
                </span>
              </div>
              <DuelChart duel={d} colour={styles[i + 1]?.colour ?? "#888"} />
            </Panel>
          ))}
          <Panel
            title="Split by split"
            description="Milliseconds for every 2 m, and the difference to Garuda now."
            bodyClassName="overflow-x-auto px-1 pb-3"
          >
            <Splits data={data} styles={styles} />
          </Panel>
        </div>
      </div>
      <div className="grid gap-3 lg:grid-cols-2 xl:grid-cols-6">
        <Panel
          className="xl:col-span-2"
          title="What a saving is worth, metre by metre"
          description="Milliseconds won by taking away 0.01 N of resistance on that metre only. Savings near the start keep paying all the way to the line."
          bodyClassName="px-3 pb-2"
        >
          <ForceValue data={data.force_value} />
        </Panel>
        <Panel
          className="xl:col-span-2"
          title="Where the energy goes"
          description="All the work the gas does on Garuda now, by where it has gone."
          bodyClassName="px-3 pb-3"
        >
          <EnergyFlow data={data} run={0} />
          <div className="flex flex-wrap gap-x-4 gap-y-1 px-2 text-xs text-muted-foreground">
            {ENERGY.filter((e) => data.runs[0].energy[e.total] > 0).map((e) => (
              <span key={e.key} className="flex items-center gap-1.5">
                <span className="size-2.5 rounded-sm" style={{ background: e.colour }} />
                {e.name},{" "}
                {((100 * data.runs[0].energy[e.total]) / data.runs[0].energy.gas).toFixed(0)} %
              </span>
            ))}
          </div>
        </Panel>
        <Panel
          className="xl:col-span-2"
          title="Grams against drag"
          description="Every point on the thick line has the same race time as Garuda now. Move across lines to win time."
          bodyClassName="px-3 pb-2"
        >
          <TradeOff data={data} styles={styles} />
        </Panel>
        <Panel
          className="xl:col-span-3"
          title="What each part costs us"
          description={
            source
              ? `Race time lost to the drag of each part, from airflow run ${source.id}${source.accepted ? "" : ", which nobody has signed off yet"}.`
              : undefined
          }
          bodyClassName="px-4 pb-4"
        >
          {data.parts.length ? (
            data.parts.map((p) => (
              <Bar
                key={p.part}
                name={PART_NAMES[p.part] ?? p.part}
                note={`${p.share_pct.toFixed(0)} % of drag`}
                value={p.ms}
                share={p.ms / worst}
              />
            ))
          ) : (
            <p className="text-sm text-muted-foreground">
              Finish an airflow run in Wind Tunnel to price every part.
            </p>
          )}
        </Panel>
        <Panel
          className="xl:col-span-3"
          title="Best use of workshop time"
          description="What one step in each direction wins."
          bodyClassName="px-4 pb-4"
        >
          {data.exchange.map((e) => (
            <Bar key={e.step} name={e.step} value={e.ms} share={Math.abs(e.ms) / best} />
          ))}
        </Panel>
      </div>
    </>
  );
}

function Bar({
  name,
  note,
  value,
  share,
}: {
  name: string;
  note?: string;
  value: number;
  share: number;
}) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 py-2">
      <span className="truncate text-sm">
        {name}
        {note && <span className="ml-2 text-xs text-muted-foreground">{note}</span>}
      </span>
      <span className="text-sm tabular">{value.toFixed(1)} ms</span>
      <span className="col-span-2 h-1.5 rounded-full bg-surface-3">
        <span
          className="block h-full rounded-full bg-brand"
          style={{ width: `${Math.max(1, 100 * share)}%` }}
        />
      </span>
    </div>
  );
}

function Numbers({
  data,
  styles,
  at,
}: {
  data: RunAnalysis;
  styles: LapStyle[];
  at: number | null;
}) {
  const rows: [string, (i: number) => string][] =
    at == null
      ? [
          ["Top speed, km/h", (i) => Math.max(...data.runs[i].speed).toFixed(1)],
          ["Speed at the line, km/h", (i) => (data.runs[i].speed.at(-1) ?? 0).toFixed(1)],
          ["Hardest push, g", (i) => Math.max(...data.runs[i].accel_g).toFixed(1)],
          ["Most drag, N", (i) => Math.max(...data.runs[i].drag).toFixed(3)],
          ["Lost to air, J", (i) => data.runs[i].energy.drag.toFixed(2)],
        ]
      : [
          ["Time, ms", (i) => (1000 * data.runs[i].t[at]).toFixed(1)],
          ["Gap, ms", (i) => (i ? signed(data.runs[i].gap_ms[at], 2) : "0")],
          ["Speed, km/h", (i) => data.runs[i].speed[at].toFixed(1)],
          ["Acceleration, g", (i) => data.runs[i].accel_g[at].toFixed(2)],
          ["Drag, N", (i) => data.runs[i].drag[at].toFixed(3)],
        ];
  return (
    <table className="w-full text-sm">
      <thead>
        <tr>
          <td>
            <span className="sr-only">Channel</span>
          </td>
          {styles.map((s, i) => (
            <th
              key={i}
              className="max-w-24 truncate pb-1.5 pl-3 text-right font-medium"
              style={{ color: s.colour }}
            >
              {i ? s.label : "Now"}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(([label, read]) => (
          <tr key={label}>
            <td className="py-1.5 text-muted-foreground">{label}</td>
            {styles.map((_, i) => (
              <td key={i} className="py-1.5 pl-3 text-right tabular">
                {read(i)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Splits({ data, styles }: { data: RunAnalysis; styles: LapStyle[] }) {
  const { edges, ms } = data.mini_sectors;
  return (
    <table className="w-full text-sm">
      <thead className="text-xs text-muted-foreground">
        <tr>
          <th className="px-3 py-1 text-left font-normal">Track</th>
          {styles.map((s, i) => (
            <th key={i} className="px-3 py-1 text-right font-normal" style={{ color: s.colour }}>
              {i ? s.label : "Now"}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {edges.slice(0, -1).map((e, k) => (
          <tr key={e} className="border-t border-border">
            <td className="px-3 py-1 text-muted-foreground tabular">
              {data.s[e]} to {data.s[edges[k + 1]]} m
            </td>
            {ms.map((row, i) => (
              <td
                key={i}
                className={cn(
                  "px-3 py-1 text-right tabular",
                  i > 0 && (row[k] < ms[0][k] ? "text-ok" : "text-destructive"),
                )}
              >
                {i ? signed(row[k] - ms[0][k], 2) : row[k].toFixed(1)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
