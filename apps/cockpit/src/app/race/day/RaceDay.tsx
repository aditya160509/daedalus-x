"use client";

import { Table } from "@/components/ui/table";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import {
  DownloadSimple as Download,
  ArrowsOutSimple as Maximize2,
  ArrowsInSimple as Minimize2,
  Trash as Trash2,
} from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";
import { BarChart } from "echarts/charts";
import { MarkAreaComponent, MarkLineComponent } from "echarts/components";
import {
  chartAxis,
  chartTheme,
  chartTooltip,
  echarts,
  useECharts,
} from "@/components/charts/useECharts";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field, selectClass } from "@/components/ui/field";
import { IconButton, Panel, SegmentedControl, Skeleton } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { Input } from "@/components/ui/input";
import { listPredictions } from "@/lib/api/predictions";
import { useNominalRace } from "@/lib/nominal";
import { PageBar } from "@/components/shell/WorkspaceTabs";
import { createPersistedStore } from "@/lib/persistedStore";
import { useHydrated } from "@/lib/useHydrated";
import { cn } from "@/lib/utils";
import { fmtSec } from "@/lib/format";
import {
  DEFAULT_SESSION,
  RACE_DAY_KEY,
  laneIntervals,
  readRaceDayLedger,
  type TimingRun,
} from "@/lib/raceDayLedger";

const SESSION_KEY = "daedalus.raceday.active-session";
const sessionStore = createPersistedStore<string>({
  key: SESSION_KEY,
  decode: (raw) => raw || DEFAULT_SESSION,
  encode: (session) => session,
  fallback: DEFAULT_SESSION,
});

echarts.use([BarChart, MarkLineComponent, MarkAreaComponent]);

/** Every run as a bar against the prediction band: the stadium history strip. */
function HistoryStrip({
  runs,
  predicted,
  low,
  high,
}: {
  runs: TimingRun[];
  predicted: number | null;
  low: number | null;
  high: number | null;
}) {
  const host = useECharts(() => {
    const t = chartTheme();
    const best = Math.min(...runs.map((r) => r.car_s));
    return {
      animation: false,
      grid: { left: 44, right: 16, top: 12, bottom: 24 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: number) => `${v.toFixed(3)} s`,
      },
      xAxis: { type: "category", data: runs.map((r, i) => `${i + 1}${r.lane}`), ...chartAxis(t) },
      yAxis: {
        type: "value",
        min: (v: { min: number }) => Math.floor((v.min - 0.05) * 20) / 20,
        ...chartAxis(t),
        axisLabel: { color: t.muted, fontSize: 12, formatter: (v: number) => v.toFixed(2) },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 18,
          data: runs.map((r) => ({
            value: r.car_s,
            itemStyle: { borderRadius: 2, color: r.car_s === best ? "#b18cff" : "#5a5a5a" },
          })),
          markLine:
            predicted != null
              ? {
                  symbol: "none",
                  silent: true,
                  lineStyle: { color: t.brand, type: "dashed" },
                  label: { color: t.muted, formatter: "predicted", position: "insideEndTop" },
                  data: [{ yAxis: predicted }],
                }
              : undefined,
          markArea:
            low != null && high != null
              ? {
                  silent: true,
                  itemStyle: { color: t.brand, opacity: 0.08 },
                  data: [[{ yAxis: low }, { yAxis: high }]],
                }
              : undefined,
        },
      ],
    };
  }, [runs, predicted, low, high]);
  return (
    <div
      ref={host}
      className="h-40 w-full"
      role="img"
      aria-label="Car time of every run against the prediction"
    />
  );
}

const signedMs = (seconds: number) => `${seconds > 0 ? "+" : ""}${(seconds * 1000).toFixed(0)}`;

function download(name: string, text: string, type: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

/** One number big enough to read from the back of a hall. */
function Big({
  label,
  value,
  unit,
  tone,
}: {
  label: string;
  value: string | null;
  unit: string;
  tone?: "best" | "good" | "slow";
}) {
  return (
    <div className="flex min-w-0 flex-col gap-3 rounded-panel bg-card px-5 py-4">
      <span className="text-sm text-muted-foreground">{label}</span>
      <div className="flex items-baseline gap-2">
        <span
          className={cn(
            value == null
              ? "flex h-12 items-center text-base text-text-3 xl:h-15"
              : "figure text-5xl leading-none font-semibold xl:text-6xl",
            tone === "best" && "text-prov-predicted",
            tone === "good" && "text-ok",
            tone === "slow" && "text-risk",
          )}
        >
          {value ?? "No run yet"}
        </span>
        {value != null && <span className="text-base text-muted-foreground">{unit}</span>}
      </div>
    </div>
  );
}

/**
 * Race-day mode and stadium (TV) view: type each timed run, compare it with the prediction,
 * and go fullscreen on a projector. Runs stay in this browser until exported.
 */
export function RaceDay() {
  const root = useRef<HTMLDivElement>(null);
  const carInput = useRef<HTMLInputElement>(null);
  const [ledger, setRuns] = useState<TimingRun[]>(readRaceDayLedger);
  const hydrated = useHydrated();
  const [session, setSession] = useState(() => sessionStore.read());
  const [newSession, setNewSession] = useState("");
  const [formError, setFormError] = useState("");
  const sessions = [...new Set([DEFAULT_SESSION, ...ledger.map((r) => r.session), session])];
  const runs = ledger.filter((r) => r.session === session);
  const intervals = laneIntervals(runs);
  const [car, setCar] = useState("");
  const [reaction, setReaction] = useState("");
  const [lane, setLane] = useState<"A" | "B">("A");
  const [full, setFull] = useState(false);

  useEffect(() => {
    try {
      localStorage.setItem(RACE_DAY_KEY, JSON.stringify(ledger));
    } catch {
      /* storage unavailable: keep in memory */
    }
  }, [ledger]);
  useEffect(() => {
    sessionStore.write(session);
  }, [session]);
  useEffect(() => {
    const on = () => setFull(document.fullscreenElement != null);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);

  const nominal = useNominalRace();
  const preds = useQuery({ queryKey: ["predictions"], queryFn: listPredictions });
  const sealed = preds.data?.at(-1);
  const predicted = sealed?.predicted.value ?? nominal.data?.timeS ?? null;
  const low = sealed?.interval_low.value ?? null;
  const high = sealed?.interval_high.value ?? null;

  const best = runs.length ? Math.min(...runs.map((r) => r.car_s)) : null;
  const last = runs.at(-1);
  const mean = runs.length ? runs.reduce((s, r) => s + r.car_s, 0) / runs.length : null;
  const reactions = runs.flatMap((r) => (r.reaction_s == null ? [] : [r.reaction_s]));
  const meanReaction = reactions.length
    ? reactions.reduce((s, r) => s + r, 0) / reactions.length
    : null;
  const inBand = (t: number) => low != null && high != null && t >= low && t <= high;

  function add() {
    const c = Number(car);
    const r = reaction.trim() === "" ? null : Number(reaction);
    if (!Number.isFinite(c) || c <= 0 || (r != null && (!Number.isFinite(r) || r < 0))) {
      setFormError("Enter a car time in seconds, like 1.050. Reaction can stay empty.");
      return;
    }
    setFormError("");
    setRuns((xs) => [
      ...xs,
      {
        id: Math.max(Date.now(), (xs.at(-1)?.id ?? 0) + 1),
        lane,
        car_s: c,
        reaction_s: r,
        session,
        at: new Date().toISOString(),
      },
    ]);
    setCar("");
    setReaction("");
  }

  function toggleFull() {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void root.current?.requestFullscreen();
  }

  const csv = () =>
    ["run,lane,car_s,reaction_s,total_s,delta_vs_pred_s,interval_same_lane_s,at"]
      .concat(
        runs.map((r, i) =>
          [
            i + 1,
            r.lane,
            r.car_s,
            r.reaction_s,
            r.reaction_s == null ? "" : (r.car_s + r.reaction_s).toFixed(4),
            predicted != null ? (r.car_s - predicted).toFixed(4) : "",
            intervals[i]?.toFixed(4) ?? "",
            r.at,
          ].join(","),
        ),
      )
      .join("\n");

  if (!hydrated) return <Skeleton className="m-3 h-96" />;

  return (
    <div
      ref={root}
      className={cn("flex flex-1 flex-col gap-3 px-3 pb-3", full && "overflow-y-auto bg-sheet p-8")}
    >
      <div className="-mx-3">
        <PageBar
          title="Race day"
          right={
            <>
              <Button
                variant="secondary"
                size="sm"
                disabled={!runs.length}
                onClick={() => download("race-day.csv", csv(), "text/csv")}
              >
                <Download /> CSV
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={!runs.length}
                onClick={() =>
                  download(
                    "race-day.json",
                    JSON.stringify({ session, predicted, low, high, runs }, null, 2),
                    "application/json",
                  )
                }
              >
                <Download /> JSON
              </Button>
              <Button variant="secondary" size="sm" onClick={toggleFull}>
                {full ? <Minimize2 /> : <Maximize2 />} {full ? "Exit" : "Big screen"}
              </Button>
            </>
          }
        >
          <p className="min-w-0 truncate text-xs text-muted-foreground">
            {predicted == null
              ? ""
              : sealed
                ? `Locked prediction ${fmtSec(predicted)} s, range ${fmtSec(low)} to ${fmtSec(high)} s`
                : `No locked prediction. Comparing with the default race car, ${fmtSec(predicted)} s, which is only an estimate`}
          </p>
        </PageBar>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Big
          label="Last run"
          value={last ? fmtSec(last.car_s) : null}
          unit="s"
          tone={
            last && last.car_s === best
              ? "best"
              : last && low != null
                ? inBand(last.car_s)
                  ? "good"
                  : "slow"
                : undefined
          }
        />
        <Big
          label="Best"
          value={best == null ? null : fmtSec(best)}
          unit="s"
          tone={best == null ? undefined : "best"}
        />
        <Big
          label={sealed ? "Against the locked prediction" : "Against the model"}
          value={last && predicted != null ? signedMs(last.car_s - predicted) : null}
          unit="ms"
          tone={last && low != null ? (inBand(last.car_s) ? "good" : "slow") : undefined}
        />
        <Big
          label="Reaction"
          value={last?.reaction_s == null ? null : fmtSec(last.reaction_s)}
          unit="s"
        />
      </div>

      <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1fr)_300px]">
        <Panel
          title={session}
          description="Runs stay in this browser until you export them."
          actions={
            runs.length > 0 && (
              <Link
                className={buttonVariants({ variant: "ghost", size: "sm" })}
                href="/race#calibration"
              >
                Use to calibrate
              </Link>
            )
          }
          bodyClassName="space-y-5 p-4 pt-3"
        >
          {runs.length === 0 ? (
            <div className="space-y-1.5 py-6">
              <p className="text-[0.9375rem]">No runs yet.</p>
              <p className="text-xs text-muted-foreground">
                Type the first car time on the right and press Enter.
              </p>
            </div>
          ) : (
            <>
              <HistoryStrip runs={runs} predicted={predicted} low={low} high={high} />
              <Table aria-label="Timed runs" className="text-sm">
                <thead className="text-xs text-muted-foreground">
                  <tr>
                    <th scope="col" className="py-1.5 text-left font-normal">
                      Run
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-left font-normal">
                      Lane
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Car, s
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Reaction, s
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Total, s
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Against prediction, ms
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Against last in lane, ms
                    </th>
                    <th scope="col" className="w-10">
                      <span className="sr-only">Delete</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {runs.map((r, i) => (
                    <tr key={r.id} className="group/run border-t border-border">
                      <td className="py-2.5 text-text-3">{i + 1}</td>
                      <td className="py-2.5 pl-4">{r.lane}</td>
                      <td
                        className={cn(
                          "py-2.5 pl-4 text-right",
                          r.car_s === best && "text-prov-predicted",
                        )}
                      >
                        {fmtSec(r.car_s)}
                      </td>
                      <td className="py-2.5 pl-4 text-right">{fmtSec(r.reaction_s)}</td>
                      <td className="py-2.5 pl-4 text-right">
                        {fmtSec(r.reaction_s == null ? null : r.car_s + r.reaction_s)}
                      </td>
                      <td
                        className={cn(
                          "py-2.5 pl-4 text-right",
                          low != null && (inBand(r.car_s) ? "text-ok" : "text-risk"),
                        )}
                      >
                        {predicted == null ? "—" : signedMs(r.car_s - predicted)}
                      </td>
                      <td className="py-2.5 pl-4 text-right text-muted-foreground">
                        {intervals[i] == null ? "—" : signedMs(intervals[i])}
                      </td>
                      <td className="text-right">
                        <IconButton
                          aria-label={`Delete run ${i + 1}`}
                          className="opacity-0 group-hover/run:opacity-100 hover:text-destructive focus-visible:opacity-100"
                          onClick={() =>
                            setRuns((xs) =>
                              xs.filter((x) => x.id !== r.id || x.session !== session),
                            )
                          }
                        >
                          <Trash2 />
                        </IconButton>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </>
          )}
        </Panel>

        <aside className="grid gap-3">
          <Panel title="Add a run" bodyClassName="p-4 pt-2">
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                add();
                carInput.current?.focus();
              }}
            >
              <div className="grid grid-cols-2 gap-3">
                <label htmlFor="rd-car" className="grid gap-1.5 text-xs text-text-2">
                  Car time, s
                  <Input
                    ref={carInput}
                    id="rd-car"
                    inputMode="decimal"
                    value={car}
                    onChange={(e) => setCar(e.target.value)}
                    size="lg"
                  />
                </label>
                <label htmlFor="rd-react" className="grid gap-1.5 text-xs text-text-2">
                  Reaction, s
                  <Input
                    id="rd-react"
                    inputMode="decimal"
                    placeholder="Optional"
                    value={reaction}
                    onChange={(e) => setReaction(e.target.value)}
                    size="lg"
                  />
                </label>
              </div>
              <SegmentedControl
                label="Lane"
                value={lane}
                onChange={setLane}
                options={[
                  { value: "A", label: "Lane A" },
                  { value: "B", label: "Lane B" },
                ]}
              />
              {formError && (
                <p role="alert" className="text-xs text-destructive">
                  {formError}
                </p>
              )}
              <Button type="submit" className="w-full">
                Add run
              </Button>
            </form>
          </Panel>
          {runs.length > 0 && (
            <Panel title="So far" bodyClassName="p-4 pt-2">
              <StatRow>
                <Stat size="sm" label="Runs" value={runs.length} />
                <Stat
                  size="sm"
                  label="Average car time"
                  value={fmtSec(mean)}
                  unit={mean == null ? undefined : "s"}
                />
                <Stat
                  size="sm"
                  label="Average reaction"
                  value={fmtSec(meanReaction)}
                  unit={meanReaction == null ? undefined : "s"}
                />
                {low != null && (
                  <Stat
                    size="sm"
                    label="Inside the prediction"
                    value={`${runs.filter((r) => inBand(r.car_s)).length} of ${runs.length}`}
                  />
                )}
              </StatRow>
            </Panel>
          )}
          <Panel title="Session" bodyClassName="space-y-4 p-4 pt-2">
            {sessions.length > 1 && (
              <Field label="Open">
                <select
                  value={session}
                  onChange={(e) => setSession(e.target.value)}
                  className={selectClass}
                >
                  {sessions.map((name) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              </Field>
            )}
            <form
              className="flex items-end gap-2"
              onSubmit={(event) => {
                event.preventDefault();
                const name = newSession.trim();
                if (name) {
                  setSession(name);
                  setNewSession("");
                }
              }}
            >
              <label
                htmlFor="race-day-new-session"
                className="grid min-w-0 flex-1 gap-1.5 text-xs text-text-2"
              >
                Start a new one
                <Input
                  id="race-day-new-session"
                  placeholder="Name"
                  value={newSession}
                  maxLength={60}
                  onChange={(e) => setNewSession(e.target.value)}
                />
              </label>
              <Button variant="secondary" type="submit" disabled={!newSession.trim()}>
                Start
              </Button>
            </form>
          </Panel>
        </aside>
      </div>
    </div>
  );
}
