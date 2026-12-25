"use client";

import { useQuery } from "@tanstack/react-query";
import { X } from "@phosphor-icons/react";
import { useEffect, useMemo, useState } from "react";
import {
  IconButton,
  Panel,
  ProvenanceBadge,
  SegmentedControl,
  Skeleton,
} from "@/components/ui/primitives";
import {
  compareLaps,
  drivenLaps,
  type DrivenLap,
  type F1SessionDetail,
  type LapComparison,
} from "@/lib/api/f1";
import { cn } from "@/lib/utils";
import { CircuitMap, type MapView } from "./CircuitMap";
import { lapTime, type LapStyle, readable, signed, TYRES } from "./format";
import { GripCircle } from "./GripCircle";
import { type Lane, LapTraces } from "./LapTraces";

const MAX_LAPS = 4;
const kilometres = (m: number) => `${(m / 1000).toFixed(1)} km`;
const OUR_COLOUR = "#2dd4bf";
const MAP_VIEWS = [
  { value: "owner", label: "Fastest" },
  { value: "speed", label: "Speed" },
  { value: "gear", label: "Gear" },
  { value: "height", label: "Height" },
] as const;
interface Pick {
  driver: number;
  lap: number;
}
/** apps/race names circuits by id; OpenF1 by town. Both come from racing/circuits.py. */
const squash = (name: string) => name.toLowerCase().replace(/[^a-z]/g, "");
const ALIAS: Record<string, string> = {
  hungaroring: "budapest",
  interlagos: "saopaulo",
  yasmarinacircuit: "yasmarina",
};
/** Real sessions exist for these, but the game does not have the circuit. */
const NOT_IN_GAME = new Set(["montecarlo", "spafrancorchamps", "suzuka", "sakhir"]);
const gameId = (circuit: string) => ALIAS[squash(circuit)] ?? squash(circuit);

export function LapBattle({ session }: { session: F1SessionDetail }) {
  const timed = useMemo(() => session.drivers.filter((d) => d.best_lap != null), [session]);
  const [picks, setPicks] = useState<Pick[]>(() =>
    timed.slice(0, 2).map((d) => ({ driver: d.number, lap: d.best_lap ?? 1 })),
  );
  const [ours, setOurs] = useState<DrivenLap[]>([]);
  const [ourLap, setOurLap] = useState("");
  const [view, setView] = useState<MapView>("owner");
  const [cursor, setCursor] = useState<number | null>(null);
  useEffect(() => {
    const read = () => setOurs(drivenLaps().filter((l) => l.circuitId === gameId(session.circuit)));
    read();
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, [session.circuit]);
  const driven = ours.find((l) => l.id === ourLap) ?? null;

  const query = useQuery({
    queryKey: ["f1-compare", session.session_key, picks, driven?.id],
    queryFn: () => compareLaps(session.session_key, picks, driven),
    enabled: picks.length > 0,
    staleTime: Infinity,
    placeholderData: (previous) => previous,
  });
  const styles = useMemo<LapStyle[]>(() => {
    const seen = new Set<string>();
    const list = picks.map((p) => {
      const d = timed.find((x) => x.number === p.driver);
      const colour = readable(d?.colour ?? "#8a8f98");
      const dashed = seen.has(colour);
      seen.add(colour);
      return { label: d?.code ?? `${p.driver}`, colour, dashed };
    });
    return driven ? [...list, { label: "You", colour: OUR_COLOUR, dashed: false }] : list;
  }, [picks, timed, driven]);
  const data = query.data && query.data.traces.length === styles.length ? query.data : null;

  const set = (i: number, pick: Pick) => setPicks((all) => all.map((p, k) => (k === i ? pick : p)));
  const next = timed.find((d) => !picks.some((p) => p.driver === d.number));

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-stretch gap-2">
        {picks.map((p, i) => {
          const d = timed.find((x) => x.number === p.driver);
          const lap = d?.laps.find((l) => l.lap === p.lap);
          return (
            <div key={i} className="flex items-center gap-3 rounded-panel bg-card py-2 pr-2 pl-3">
              <span className="h-9 w-1 rounded-full" style={{ background: styles[i].colour }} />
              <div className="grid gap-1">
                <select
                  aria-label={`Driver ${i + 1}`}
                  value={p.driver}
                  onChange={(e) => {
                    const to = timed.find((x) => x.number === Number(e.target.value));
                    if (to) set(i, { driver: to.number, lap: to.best_lap ?? 1 });
                  }}
                  className="h-7 px-2 text-sm font-medium"
                >
                  {timed.map((x) => (
                    <option key={x.number} value={x.number}>
                      {x.position ? `P${x.position} ` : ""}
                      {x.name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label={`Lap of driver ${i + 1}`}
                  value={p.lap}
                  onChange={(e) => set(i, { ...p, lap: Number(e.target.value) })}
                  className="h-7 px-2 text-xs"
                >
                  {d?.laps.map((l) => (
                    <option key={l.lap} value={l.lap}>
                      Lap {l.lap}, {lapTime(l.time)}
                      {l.lap === d.best_lap ? ", best" : ""}
                    </option>
                  ))}
                </select>
              </div>
              <div className="min-w-24">
                <div className="figure text-xl font-semibold tabular">{lapTime(lap?.time)}</div>
                {lap?.tyre && (
                  <div className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">
                    <span
                      className="size-2.5 rounded-full border-2"
                      style={{ borderColor: TYRES[lap.tyre.compound] }}
                    />
                    {lap.tyre.compound.toLowerCase()}, {lap.tyre.age} laps old
                  </div>
                )}
              </div>
              {picks.length > 1 && (
                <IconButton
                  aria-label={`Remove ${d?.name}`}
                  onClick={() => setPicks((all) => all.filter((_, k) => k !== i))}
                >
                  <X />
                </IconButton>
              )}
            </div>
          );
        })}
        {next && picks.length < MAX_LAPS && (
          <button
            type="button"
            onClick={() =>
              setPicks((all) => [...all, { driver: next.number, lap: next.best_lap ?? 1 }])
            }
            className="rounded-panel border border-dashed border-line-strong px-4 text-sm text-muted-foreground hover:text-foreground"
          >
            Add a driver
          </button>
        )}
        {!NOT_IN_GAME.has(squash(session.circuit)) && (
          <div className="flex items-center gap-3 rounded-panel bg-card py-2 pr-3 pl-3">
            <span className="h-9 w-1 rounded-full" style={{ background: OUR_COLOUR }} />
            {ours.length ? (
              <label className="grid gap-1 text-xs text-muted-foreground">
                Your lap in Garuda
                <select
                  value={ourLap}
                  onChange={(e) => setOurLap(e.target.value)}
                  className="h-7 px-2 text-sm"
                >
                  <option value="">Not shown</option>
                  {ours.map((l) => (
                    <option key={l.id} value={l.id}>
                      {lapTime(l.lapTime)}, {new Date(l.savedAt).toLocaleDateString()}
                    </option>
                  ))}
                </select>
              </label>
            ) : (
              <a
                href={`/drive/?circuit=${gameId(session.circuit)}`}
                className="text-sm underline-offset-4 hover:underline"
              >
                Drive this circuit to add your lap
              </a>
            )}
          </div>
        )}
      </div>
      {query.error && (
        <p role="alert" className="text-sm text-destructive">
          {query.error.message}
        </p>
      )}
      {data ? (
        <Charts
          data={data}
          styles={styles}
          view={view}
          onView={setView}
          cursor={cursor}
          onCursor={setCursor}
          source={session.source}
        />
      ) : (
        !query.error && <Skeleton className="h-[70dvh]" />
      )}
    </div>
  );
}

function Charts({
  data,
  styles,
  view,
  onView,
  cursor,
  onCursor,
  source,
}: {
  data: LapComparison;
  styles: LapStyle[];
  view: MapView;
  onView: (v: MapView) => void;
  cursor: number | null;
  onCursor: (i: number | null) => void;
  source: string;
}) {
  const at = cursor;
  const lanes = useMemo<Lane[]>(() => {
    const read = (name: "speed" | "throttle" | "brake" | "gear" | "lat_g" | "long_g") =>
      data.traces.map((trace) => trace[name]);
    return [
      { title: "Speed, km/h", grow: 3.2, lines: read("speed") },
      { title: "Gap to first lap, s (up is slower)", grow: 1.7, lines: data.delta },
      { title: "Throttle, %", grow: 1, lines: read("throttle"), range: [-5, 105] },
      { title: "Brake", grow: 0.7, lines: read("brake"), range: [-8, 108], steps: true },
      { title: "Gear", grow: 1, lines: read("gear"), range: [0.5, 8.5], steps: true },
      { title: "Cornering, g (left is up)", grow: 1.2, lines: read("lat_g") },
      { title: "Speeding up and braking, g", grow: 1.2, lines: read("long_g") },
    ];
  }, [data]);
  const marks = useMemo(() => data.corners.map((c) => ({ at: c.s, name: c.name })), [data]);
  return (
    <>
      <div className="grid gap-3 xl:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        <Panel
          title="Lap traces"
          description="Drag to zoom, double-click to zoom out. Real telemetry comes about four times a second, so read gaps to a few hundredths."
          actions={<ProvenanceBadge value="measured" title={source} />}
          bodyClassName="flex-1 p-2"
        >
          <div className="h-full min-h-[46rem]">
            <LapTraces
              x={data.s}
              lanes={lanes}
              marks={marks}
              styles={styles}
              label={`Speed, gap, pedals, gear and g-force of ${styles.map((s) => s.label).join(", ")} along the lap`}
              formatX={kilometres}
              onCursor={onCursor}
            />
          </div>
        </Panel>
        <div className="grid content-start gap-3">
          <Panel
            title="Circuit"
            actions={
              <SegmentedControl
                label="Colour by"
                options={MAP_VIEWS}
                value={view}
                onChange={onView}
              />
            }
            bodyClassName="p-2"
          >
            <div className="h-80">
              <CircuitMap data={data} styles={styles} view={view} index={at} />
            </div>
          </Panel>
          <Panel
            title={at == null ? "Lap in numbers" : `At ${Math.round(data.s[at])} m`}
            bodyClassName="px-4 pb-4"
          >
            {at == null ? (
              <Totals data={data} styles={styles} />
            ) : (
              <Now data={data} styles={styles} at={at} />
            )}
          </Panel>
          <Panel
            title="Grip used"
            description="Every dot is a moment of the lap: cornering sideways, speeding up and braking up and down. A fuller circle uses more of the tyre."
            bodyClassName="p-2"
          >
            <div className="h-64">
              <GripCircle data={data} styles={styles} />
            </div>
          </Panel>
        </div>
      </div>
      <Corners data={data} styles={styles} />
    </>
  );
}

const cell = "px-3 py-1.5 text-right tabular";

function Head({ styles }: { styles: LapStyle[] }) {
  return (
    <thead>
      <tr>
        <td className={cell}>
          <span className="sr-only">Corner</span>
        </td>
        {styles.map((s, i) => (
          <th key={i} className="px-3 pb-1.5 text-right font-medium" style={{ color: s.colour }}>
            {s.label}
          </th>
        ))}
      </tr>
    </thead>
  );
}

function Now({ data, styles, at }: { data: LapComparison; styles: LapStyle[]; at: number }) {
  const rows: [string, (i: number) => string][] = [
    ["Speed, km/h", (i) => data.traces[i].speed[at].toFixed(0)],
    ["Gap, s", (i) => (i ? signed(data.delta[i][at]) : "0")],
    ["Throttle, %", (i) => data.traces[i].throttle[at].toFixed(0)],
    ["Brake", (i) => (data.traces[i].brake[at] > 50 ? "on" : "off")],
    ["Gear", (i) => `${data.traces[i].gear[at]}`],
    ["Cornering, g", (i) => Math.abs(data.traces[i].lat_g[at]).toFixed(1)],
  ];
  return <Rows styles={styles} rows={rows} />;
}

const TOTALS: [string, string, number][] = [
  ["Top speed, km/h", "top_speed", 0],
  ["Average, km/h", "mean_speed", 1],
  ["Full throttle, % of lap", "full_throttle_pct", 1],
  ["Braking, % of lap", "braking_pct", 1],
  ["Coasting, % of lap", "coasting_pct", 1],
  ["Hardest corner, g", "peak_corner_g", 1],
];

function Totals({ data, styles }: { data: LapComparison; styles: LapStyle[] }) {
  return (
    <Rows
      styles={styles}
      rows={TOTALS.map(([label, key, digits]) => [
        label,
        (i: number) => (data.summary[i][key] ?? 0).toFixed(digits),
      ])}
    />
  );
}

function Rows({ styles, rows }: { styles: LapStyle[]; rows: [string, (i: number) => string][] }) {
  return (
    <table className="w-full text-sm">
      <Head styles={styles} />
      <tbody>
        {rows.map(([label, read]) => (
          <tr key={label}>
            <td className="py-1.5 text-muted-foreground">{label}</td>
            {styles.map((_, i) => (
              <td key={i} className={cell}>
                {read(i)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Where the time goes: each lap against the first, corner by corner. */
function Corners({ data, styles }: { data: LapComparison; styles: LapStyle[] }) {
  const others = styles.slice(1);
  return (
    <Panel
      title="Corner by corner"
      description="Slowest speed, braking distance before that point, distance to full throttle after it, and time won or lost against the first lap within 90 m either side."
      bodyClassName="overflow-x-auto px-1 pb-3"
    >
      <table className="w-full min-w-[46rem] text-sm">
        <thead className="text-xs text-muted-foreground">
          <tr>
            <th className="px-3 py-1.5 text-left font-normal">Turn</th>
            {["Slowest, km/h", "Brakes at, m before", "Full throttle, m after", "Peak g"].map(
              (h) => (
                <th key={h} colSpan={styles.length} className="px-3 py-1.5 text-right font-normal">
                  {h}
                </th>
              ),
            )}
            {others.map((s, i) => (
              <th key={i} className="px-3 py-1.5 text-right font-normal">
                <span style={{ color: s.colour }}>{s.label}</span> gains or loses, s
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.corners.map((corner) => {
            const best = Math.max(...corner.laps.map((l) => l.min_speed));
            return (
              <tr key={`${corner.name}-${corner.s}`} className="border-t border-border">
                <td className="px-3 py-1.5 font-medium">{corner.name}</td>
                {corner.laps.map((l, i) => (
                  <td
                    key={i}
                    className={cn(cell, l.min_speed === best && "font-semibold")}
                    style={{ color: styles[i].colour }}
                  >
                    {l.min_speed.toFixed(0)}
                  </td>
                ))}
                {corner.laps.map((l, i) => (
                  <td key={i} className={cell}>
                    {l.brake_m ?? <span className="text-text-3">flat</span>}
                  </td>
                ))}
                {corner.laps.map((l, i) => (
                  <td key={i} className={cell}>
                    {l.full_throttle_m ?? <span className="text-text-3">later</span>}
                  </td>
                ))}
                {corner.laps.map((l, i) => (
                  <td key={i} className={cell}>
                    {l.peak_g.toFixed(1)}
                  </td>
                ))}
                {corner.laps.slice(1).map((l, i) => (
                  <td key={i} className={cell} aria-label={`${signed(l.gained_s, 2)} seconds`}>
                    <span className="flex items-center justify-end gap-2">
                      <span aria-hidden className="relative h-1.5 w-20 rounded-full bg-surface-3">
                        <span
                          className={cn(
                            "absolute top-0 h-full rounded-full",
                            l.gained_s < 0 ? "bg-ok" : "bg-destructive",
                          )}
                          style={{
                            width: `${Math.min(50, Math.abs(l.gained_s) * 200)}%`,
                            [l.gained_s < 0 ? "right" : "left"]: "50%",
                          }}
                        />
                      </span>
                      <span
                        className={cn(
                          "w-14",
                          l.gained_s < -0.005
                            ? "text-ok"
                            : l.gained_s > 0.005 && "text-destructive",
                        )}
                      >
                        {signed(l.gained_s, 2)}
                      </span>
                    </span>
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </Panel>
  );
}
