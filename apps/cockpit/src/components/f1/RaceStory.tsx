"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Panel, ProvenanceBadge, SegmentedControl, Skeleton } from "@/components/ui/primitives";
import { type F1Race, getF1Race } from "@/lib/api/f1";
import { cn } from "@/lib/utils";
import { lapTime, readable, signed, TYRES } from "./format";

const VIEWS = [
  { value: "position", label: "Positions" },
  { value: "gap", label: "Gap to leader" },
  { value: "pace", label: "Lap times" },
] as const;
type View = (typeof VIEWS)[number]["value"];

/** How a race was won: order, gaps, pace, tyres and what race control did. */
export function RaceStory({ sessionKey }: { sessionKey: number }) {
  const race = useQuery({
    queryKey: ["f1-race", sessionKey],
    queryFn: () => getF1Race(sessionKey),
    staleTime: Infinity,
  });
  if (race.error)
    return (
      <p role="alert" className="text-sm text-destructive">
        {race.error.message}
      </p>
    );
  return race.data ? <Story race={race.data} /> : <Skeleton className="h-[70dvh]" />;
}

function Story({ race }: { race: F1Race }) {
  const [view, setView] = useState<View>("position");
  const [focus, setFocus] = useState<number | null>(null);
  const names = useMemo(() => new Map(race.drivers.map((d) => [d.number, d])), [race]);
  const cautions = race.control.filter(
    (m) =>
      /SAFETY CAR (DEPLOYED|IN THIS LAP)|VSC DEPLOYED|RED FLAG/.test(m.text) &&
      m.lap &&
      m.lap < race.last_lap,
  );
  return (
    <div className="grid gap-3 xl:grid-cols-[minmax(0,2.4fr)_minmax(0,1fr)]">
      <Panel
        title={`${race.circuit} ${race.year}`}
        description="Order at the end of every lap, from the time each car crossed the line."
        actions={
          <>
            <SegmentedControl label="Chart" options={VIEWS} value={view} onChange={setView} />
            <ProvenanceBadge value="measured" title={race.source} />
          </>
        }
        bodyClassName="p-2"
      >
        <LapChart race={race} view={view} focus={focus} cautions={cautions} />
      </Panel>
      <Panel title="Result" bodyClassName="px-2 pb-3">
        <ol className="text-sm">
          {race.drivers.map((d) => {
            const gap = race.lines.find((l) => l.number === d.number)?.gap.at(-1);
            return (
              <li key={d.number}>
                <button
                  type="button"
                  aria-pressed={focus === d.number}
                  onClick={() => setFocus(focus === d.number ? null : d.number)}
                  className={cn(
                    "flex h-7 w-full items-center gap-2 rounded-md px-2 text-left hover:bg-accent",
                    focus === d.number && "bg-accent",
                  )}
                >
                  <span className="w-5 text-right text-muted-foreground tabular">
                    {d.position ?? ""}
                  </span>
                  <span
                    className="h-4 w-1 rounded-full"
                    style={{ background: readable(d.colour) }}
                  />
                  <span className="flex-1 truncate">{d.name}</span>
                  <span className="text-muted-foreground tabular">
                    {d.position === 1 ? "won" : gap != null ? signed(gap, 1) : "out or lapped"}
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </Panel>
      <Panel
        title="Tyres"
        description="Each bar is a set of tyres; the number is how many laps it did."
        bodyClassName="px-4 pb-4"
      >
        <div className="grid gap-1">
          {race.drivers.map((d) => {
            const stints = race.lines.find((l) => l.number === d.number)?.stints ?? [];
            return (
              <div key={d.number} className="flex items-center gap-3 text-xs">
                <span className="w-9 text-muted-foreground">{d.code}</span>
                <div className="relative h-5 flex-1">
                  {stints.map((s) => (
                    <span
                      key={`${s.from}-${s.compound}`}
                      title={`${s.compound.toLowerCase()}, laps ${s.from} to ${s.to}`}
                      className="absolute flex h-full items-center justify-center rounded-sm font-medium text-black tabular"
                      style={{
                        left: `${(100 * (s.from - 1)) / race.last_lap}%`,
                        width: `calc(${(100 * (s.to - s.from + 1)) / race.last_lap}% - 2px)`,
                        background: TYRES[s.compound] ?? TYRES.UNKNOWN,
                        opacity: focus == null || focus === d.number ? 1 : 0.3,
                      }}
                    >
                      {s.to - s.from + 1}
                    </span>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-3 flex gap-4 text-xs text-muted-foreground">
          {[...new Set(race.lines.flatMap((l) => l.stints.map((s) => s.compound)))].map((c) => (
            <span key={c} className="flex items-center gap-1.5">
              <span
                className="size-2.5 rounded-sm"
                style={{ background: TYRES[c] ?? TYRES.UNKNOWN }}
              />
              {c.toLowerCase()}
            </span>
          ))}
        </div>
      </Panel>
      <div className="grid content-start gap-3">
        <Panel
          title="How fast the tyres wore"
          description={race.tyre_wear.note}
          bodyClassName="px-4 pb-4"
        >
          {race.tyre_wear.fits.map((f) => (
            <div key={f.compound} className="flex items-baseline gap-2 py-1 text-sm">
              <span className="size-2.5 rounded-full" style={{ background: TYRES[f.compound] }} />
              <span className="flex-1">{f.compound.toLowerCase()}</span>
              {f.ms_error > Math.abs(f.ms_per_lap) ? (
                <span className="text-muted-foreground">too few laps to tell</span>
              ) : (
                <>
                  <span className="figure text-lg font-semibold">{f.ms_per_lap.toFixed(0)}</span>
                  <span className="text-xs text-muted-foreground">
                    ± {f.ms_error.toFixed(0)} ms slower each lap
                  </span>
                </>
              )}
            </div>
          ))}
          {!race.tyre_wear.fits.length && (
            <p className="text-sm text-muted-foreground">{race.tyre_wear.note}</p>
          )}
          {race.tyre_wear.fuel_ms_per_lap != null && (
            <p className="pt-2 text-xs text-muted-foreground">
              Burning fuel gave back {Math.abs(race.tyre_wear.fuel_ms_per_lap).toFixed(0)} ms a lap.
            </p>
          )}
        </Panel>
        <Panel title="Pit stops" bodyClassName="max-h-52 overflow-y-auto px-4 pb-3">
          <table className="w-full text-sm">
            <tbody>
              {race.pit_stops
                .filter((p) => p.lap > 1 && p.lane_s != null && p.lane_s < 90)
                .map((p, i) => (
                  <tr key={i}>
                    <td className="py-0.5 text-muted-foreground">Lap {p.lap}</td>
                    <td>{names.get(p.number)?.code}</td>
                    <td className="text-right tabular">
                      {p.stop_s != null ? `${p.stop_s.toFixed(1)} s still` : ""}
                    </td>
                    <td className="text-right text-muted-foreground tabular">
                      {p.lane_s?.toFixed(1)} s in lane
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </Panel>
        <Panel title="Race control" bodyClassName="max-h-52 overflow-y-auto px-4 pb-3">
          <ul className="grid gap-1.5 text-xs">
            {race.control.map((m, i) => (
              <li key={i} className="flex gap-2">
                <span className="w-12 shrink-0 text-muted-foreground tabular">
                  Lap {m.lap ?? 0}
                </span>
                <span className="lowercase first-letter:uppercase">{m.text}</span>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </div>
  );
}

function LapChart({
  race,
  view,
  focus,
  cautions,
}: {
  race: F1Race;
  view: View;
  focus: number | null;
  cautions: F1Race["control"];
}) {
  const host = useECharts(() => {
    const t = chartTheme();
    const seen = new Set<string>();
    const slowest = Math.min(...race.drivers.map((d) => d.best_time ?? 1e9)) * 1.12;
    const series = race.drivers.map((d) => {
      const line = race.lines.find((l) => l.number === d.number);
      const colour = readable(d.colour);
      const dashed = seen.has(colour);
      seen.add(colour);
      const values: (number | null)[][] =
        view === "pace"
          ? d.laps.map((l) => [l.lap, l.time < slowest ? l.time : null])
          : ((view === "position" ? line?.position : line?.gap)?.map((v, i) => [i + 1, v]) ?? []);
      const quiet = focus != null && focus !== d.number;
      return {
        name: d.code,
        type: "line" as const,
        data: values,
        showSymbol: false,
        z: focus === d.number ? 5 : 2,
        lineStyle: {
          color: colour,
          width: focus === d.number ? 3 : 1.8,
          type: dashed ? ("dashed" as const) : ("solid" as const),
          opacity: quiet ? 0.15 : 1,
        },
        itemStyle: { color: colour },
        endLabel: {
          show: view !== "pace" && !quiet,
          formatter: "{a}",
          color: colour,
          fontSize: 11,
          fontFamily: t.mono,
        },
        emphasis: { focus: "series" as const },
      };
    });
    return {
      animation: false,
      grid: { left: 52, right: 48, top: 16, bottom: 34 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "item",
        formatter: (p: { seriesName?: string; value?: unknown }) => {
          const [lap, v] = p.value as [number, number];
          const text =
            view === "position" ? `P${v}` : view === "gap" ? `${signed(v, 1)} s` : lapTime(v);
          return `${p.seriesName}, lap ${lap}: ${text}`;
        },
      },
      xAxis: {
        ...chartAxis(t),
        type: "value",
        min: 1,
        max: race.last_lap,
        name: "Lap",
        nameLocation: "middle",
        nameGap: 22,
        splitLine: { show: false },
      },
      yAxis: {
        ...chartAxis(t),
        type: "value",
        inverse: view !== "pace",
        scale: true,
        min: view === "position" ? 1 : undefined,
        max: view === "position" ? race.drivers.length : undefined,
        interval: view === "position" ? 1 : undefined,
        axisLabel: {
          ...chartAxis(t).axisLabel,
          formatter: (v: number) => (view === "pace" ? lapTime(v).slice(0, 6) : `${v}`),
        },
      },
      series: [
        ...series,
        {
          type: "line" as const,
          data: [],
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: t.risk, type: "dotted" as const },
            label: { color: t.risk, fontSize: 10, formatter: "{b}" },
            data: cautions.map((c) => ({
              name: /RED/.test(c.text)
                ? "Red flag"
                : /VSC/.test(c.text)
                  ? "VSC"
                  : /IN THIS/.test(c.text)
                    ? "SC in"
                    : "SC",
              xAxis: c.lap ?? 0,
            })),
          },
        },
      ],
    };
  }, [race, view, focus, cautions]);
  return <div ref={host} role="img" aria-label="Race lap chart" className="h-[34rem] w-full" />;
}
