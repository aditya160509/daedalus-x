"use client";

import { usePage } from "@/lib/navigation";
import { IconButton } from "@/components/ui/primitives";
import { Slider } from "@/components/ui/slider";
import { designGlbUrl } from "@/lib/api/design";
import { cn } from "@/lib/utils";
import type { RaceCamera } from "@/scene/race/cameras";
import type { Race } from "@/scene/race/createRace";
import {
  ArrowCounterClockwise,
  ArrowsInSimple,
  ArrowsOutSimple,
  Camera,
  CloudRain,
  FlagCheckered,
  Info,
  Pause,
  Play,
  WarningCircle,
} from "@phosphor-icons/react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { clampedSampleAt, finishTime, timeAtDistance, velocityAt } from "./raceMath";
import type { RaceTrace } from "./useRaceCar";

const SPEEDS = [
  { value: 0.0625, label: "1/16" },
  { value: 0.125, label: "1/8" },
  { value: 0.25, label: "1/4" },
  { value: 1, label: "Real" },
] as const;

const CAMERAS: { value: RaceCamera; label: string }[] = [
  { value: "auto", label: "Director" },
  { value: "chase", label: "Chase" },
  { value: "front", label: "Front" },
  { value: "side", label: "Side" },
  { value: "onboard", label: "Onboard" },
  { value: "top", label: "Drone" },
  { value: "finish", label: "Finish" },
];

/** The page hears the clock this often while it runs; the picture itself runs at 60 a second. */
const REPORT_MS = 120;

interface Numbers {
  clock: HTMLElement | null;
  speed: HTMLElement | null;
  gap: HTMLElement | null;
  marker: HTMLElement | null;
  rival: HTMLElement | null;
  push: HTMLElement | null;
  bar: HTMLElement | null;
  metres: HTMLElement | null;
}

/** The race as a broadcast. The scene owns the clock; numbers on top are written straight to the page. */
export function RaceReplay({
  trackM,
  designId,
  ghostDesignId,
  primary,
  ghost,
  cursor,
  onCursor,
  primaryName = "Car",
  comparisonName = "Comparison",
}: {
  trackM: number;
  designId: string;
  ghostDesignId: string | null;
  primary: RaceTrace;
  ghost: RaceTrace | null;
  cursor: number;
  onCursor: (t: number) => void;
  primaryName?: string;
  comparisonName?: string;
}) {
  const root = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const race = useRef<Race | null>(null);
  const numbers = useRef<Numbers>({
    clock: null,
    speed: null,
    gap: null,
    push: null,
    bar: null,
    metres: null,
    marker: null,
    rival: null,
  });
  const endRef = useRef(0);
  const sent = useRef({ at: 0, t: cursor });
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [lights, setLights] = useState(0);
  const [rate, setRate] = useState(0.125);
  const [camera, setCamera] = useState<RaceCamera>("auto");
  const [full, setFull] = useState(false);
  const [wet, setWet] = useState(true);

  const finish = finishTime(primary, trackM);
  const ghostFinish = ghost ? finishTime(ghost, trackM) : null;
  const endTime = Math.max(primary.time.at(-1) ?? 0, ghost?.time.at(-1) ?? 0);
  const peak = useMemo(
    () => Math.max(...primary.time.map((at) => velocityAt(at, primary) ?? 0)),
    [primary],
  );
  const photo = Math.min(finish ?? Infinity, ghostFinish ?? Infinity);
  const done = cursor >= endTime - 1e-6 && !playing;

  const write = (t: number) => {
    const n = numbers.current;
    const x = Math.min(trackM, clampedSampleAt(t, primary.time, primary.position) ?? 0);
    const gx = ghost ? Math.min(trackM, clampedSampleAt(t, ghost.time, ghost.position) ?? 0) : null;
    if (n.clock) n.clock.textContent = Math.min(t, finish ?? t).toFixed(3);
    if (n.speed)
      n.speed.textContent = (
        (finish !== null && t > finish ? 0 : (velocityAt(t, primary) ?? 0)) * 3.6
      ).toFixed(0);
    if (n.push || n.bar) {
      // Pull over 10 ms of race, in g: the number a driver would feel.
      const ahead = velocityAt(Math.min(endTime, t + 0.005), primary) ?? 0;
      const behind = velocityAt(Math.max(0, t - 0.005), primary) ?? 0;
      const past = finish !== null && t > finish;
      if (n.push)
        n.push.textContent = (past ? 0 : (ahead - behind) / 0.01 / 9.81)
          .toFixed(1)
          .replace("-", "−");
      if (n.bar)
        n.bar.style.width = `${100 * (past ? 0 : (velocityAt(t, primary) ?? 0) / Math.max(peak, 0.01))}%`;
    }
    if (n.metres) n.metres.textContent = x.toFixed(1);
    if (n.marker) n.marker.style.left = `${(100 * x) / trackM}%`;
    if (n.rival && gx !== null) n.rival.style.left = `${(100 * gx) / trackM}%`;
    if (n.gap && ghost) {
      const common = Math.min(x, gx ?? x);
      const a = timeAtDistance(common, primary.time, primary.position);
      const b = timeAtDistance(common, ghost.time, ghost.position);
      const ms = a !== null && b !== null ? (b - a) * 1000 : 0;
      n.gap.textContent = `${ms >= 0 ? "+" : "−"}${(Math.abs(ms) / 1000).toFixed(3)}`;
    }
  };
  const live = useRef({ write, onCursor });
  useEffect(() => {
    live.current = { write, onCursor };
  });

  useEffect(() => {
    const element = canvas.current;
    if (!element) return undefined;
    let gone = false;
    let made: Race | null = null;
    void (async () => {
      try {
        const { createRace } = await import("@/scene/race/createRace");
        if (gone) return;
        made = await createRace(
          element,
          {
            trackM,
            carUrl: designGlbUrl(designId),
            ghostUrl: ghostDesignId ? designGlbUrl(ghostDesignId) : null,
          },
          {
            frame: (t, lit) => {
              setLights(lit);
              live.current.write(t);
              const now = performance.now();
              if (now - sent.current.at < REPORT_MS) return;
              sent.current = { at: now, t };
              live.current.onCursor(t);
            },
            end: () => {
              setPlaying(false);
              const t = Math.max(0, endRef.current);
              sent.current = { at: 0, t };
              live.current.onCursor(t);
            },
            free: () => setCamera("free"),
          },
        );
        if (gone) {
          made.dispose();
          return;
        }
        race.current = made;
        setReady(true);
      } catch (cause) {
        if (!gone) setError(cause instanceof Error ? cause.message : String(cause));
      }
    })();
    return () => {
      gone = true;
      race.current = null;
      made?.dispose();
    };
  }, [trackM, designId, ghostDesignId]);

  useEffect(() => {
    endRef.current = endTime;
    if (ready) race.current?.traces(primary, ghost);
  }, [ready, primary, ghost, endTime]);

  // Follow the shared cursor when another chart moves it, but not our own echo.
  useEffect(() => {
    live.current.write(cursor);
    if (!ready || cursor === sent.current.t) return;
    sent.current = { at: 0, t: cursor };
    race.current?.seek(cursor);
    setPlaying(false);
  }, [ready, cursor]);

  useEffect(() => {
    if (ready) race.current?.camera(camera);
  }, [ready, camera]);

  useEffect(() => {
    if (ready) race.current?.weather(wet);
  }, [ready, wet]);

  useEffect(() => {
    const on = () => setFull(document.fullscreenElement === root.current);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);

  const jump = (t: number) => {
    sent.current = { at: 0, t };
    race.current?.seek(t);
    setPlaying(false);
    setLights(0);
    live.current.write(t);
    onCursor(t);
  };
  const { active } = usePage();
  const toggle = () => {
    if (playing) {
      race.current?.pause();
      setLights(0);
    } else race.current?.play(rate, true);
    setPlaying(!playing);
  };
  const changeRate = (next: number) => {
    setRate(next);
    if (playing) race.current?.play(next, false);
  };
  const photoFinish = () => {
    jump(Math.max(0, photo - 0.12));
    setCamera("finish");
    setRate(0.0625);
    race.current?.camera("finish");
    race.current?.play(0.0625, false);
    setPlaying(true);
  };

  // Space plays or pauses, unless a button or a text field would use it. The time slider would not.
  useEffect(() => {
    if (!active) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.code !== "Space" || event.metaKey || event.ctrlKey || event.altKey) return;
      const on = event.target;
      const onSlider = on instanceof HTMLInputElement && on.type === "range";
      if (on !== document.body && !(onSlider && root.current?.contains(on))) return;
      event.preventDefault();
      toggle();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const save = async () => {
    const blob = await race.current?.snapshot();
    if (!blob) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `race-${designId}.png`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30_000);
  };

  const order = useMemo(() => {
    const rows = [{ name: primaryName, finish, mine: true }];
    if (ghost) rows.push({ name: comparisonName, finish: ghostFinish, mine: false });
    return rows.toSorted((a, b) => (a.finish ?? Infinity) - (b.finish ?? Infinity));
  }, [primaryName, comparisonName, finish, ghostFinish, ghost]);

  return (
    <div ref={root} className="relative h-full overflow-hidden rounded-panel bg-black">
      <canvas
        key={`${designId}|${ghostDesignId}|${trackM}`}
        ref={canvas}
        aria-label={`Race replay of ${primaryName}${ghost ? ` against ${comparisonName}` : ""}`}
        className={cn(
          "absolute inset-0 size-full touch-none transition-opacity duration-700",
          ready ? "opacity-100" : "opacity-0",
        )}
      />
      {!ready && (
        <div className="absolute inset-0 grid place-items-center text-sm text-muted-foreground">
          {error ? (
            <p role="alert" className="flex max-w-md items-start gap-2 text-destructive">
              <WarningCircle className="mt-0.5 size-4 shrink-0" /> The race could not start: {error}
            </p>
          ) : (
            <p className="animate-pulse">Rolling the cars to the grid</p>
          )}
        </div>
      )}

      <div className="pointer-events-none absolute inset-x-4 top-3 flex items-start justify-between gap-4">
        <div className="w-60 overflow-hidden rounded-lg bg-popover/90 text-sm">
          <div className="flex items-baseline gap-1.5 px-3 pt-2.5 pb-2">
            <span
              ref={(node) => {
                numbers.current.clock = node;
              }}
              className="figure text-3xl leading-none font-semibold"
            >
              0.000
            </span>
            <span className="text-text-2">s</span>
          </div>
          <ol className="pb-1.5" aria-label="Predicted finishing order">
            {order.map((row, i) => (
              <li key={row.mine ? "car" : "rival"} className="flex items-center gap-2 px-3 py-1">
                <span className="tabular w-3 text-text-2">{done ? i + 1 : ""}</span>
                <span
                  aria-hidden
                  className={cn(
                    "h-3.5 w-1 rounded-full",
                    row.mine ? "bg-[#12a5b5]" : "bg-[#7fb0ff]",
                  )}
                />
                <span className="min-w-0 flex-1 truncate">{row.name}</span>
                {done ? (
                  <span className="tabular">{row.finish?.toFixed(3) ?? "No finish"}</span>
                ) : (
                  !row.mine && (
                    <span
                      ref={(node) => {
                        numbers.current.gap = node;
                      }}
                      className="tabular text-text-2"
                    />
                  )
                )}
              </li>
            ))}
          </ol>
        </div>
        <div className="pointer-events-auto flex rounded-lg bg-popover/90 p-0.5">
          <Tooltip>
            <TooltipTrigger asChild>
              <IconButton aria-label="About this replay">
                <Info />
              </IconButton>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-72">
              Both cars move exactly as the race model predicts. The circuit, the rain, the spray,
              the gas cloud and the roll-out after the line are scenery; the model runs on a dry
              track.
            </TooltipContent>
          </Tooltip>
          <IconButton
            aria-label="Photo finish"
            title="Photo finish"
            disabled={!ready || !Number.isFinite(photo)}
            onClick={photoFinish}
          >
            <FlagCheckered />
          </IconButton>
          <IconButton
            aria-label="Rain"
            title={wet ? "Rain on (scenery only)" : "Rain off"}
            aria-pressed={wet}
            onClick={() => setWet((value) => !value)}
          >
            <CloudRain weight={wet ? "fill" : "regular"} />
          </IconButton>
          <IconButton aria-label="Save picture" title="Save picture" onClick={() => void save()}>
            <Camera />
          </IconButton>
          <IconButton
            aria-label={full ? "Leave full screen" : "Full screen"}
            title={full ? "Leave full screen" : "Full screen"}
            onClick={() =>
              void (full ? document.exitFullscreen() : root.current?.requestFullscreen())
            }
          >
            {full ? <ArrowsInSimple /> : <ArrowsOutSimple />}
          </IconButton>
        </div>
      </div>

      {lights > 0 && (
        <div
          role="status"
          aria-label={`${lights} of 5 start lights`}
          className="pointer-events-none absolute inset-x-0 top-6 flex justify-center gap-2.5"
        >
          {Array.from({ length: 5 }, (_, i) => (
            <span
              key={i}
              className={cn(
                "size-9 rounded-full",
                i < lights ? "bg-[#ff2a1c] shadow-[0_0_28px_#ff2a1c]" : "bg-black/60",
              )}
            />
          ))}
        </div>
      )}

      <div className="pointer-events-none absolute inset-x-4 bottom-4 flex flex-col gap-3">
        <div className="flex items-end justify-between gap-4 [text-shadow:0_1px_12px_#000]">
          {done && order[0]?.finish != null ? (
            <div className="rounded-lg bg-popover/90 px-4 py-2.5 [text-shadow:none]">
              <p className="text-lg font-semibold">
                {order[0].name} {order.length > 1 ? "wins" : "finishes"}
              </p>
              <p className="tabular text-sm text-text-2">
                {order[0].finish.toFixed(3)} s
                {order[1]?.finish != null &&
                  `, ${(order[1].finish - order[0].finish).toFixed(3)} s ahead`}
              </p>
            </div>
          ) : (
            <p className="text-sm text-text-2">
              <span
                ref={(node) => {
                  numbers.current.metres = node;
                }}
                className="figure text-2xl font-semibold text-foreground"
              >
                0.0
              </span>{" "}
              of {trackM} m
            </p>
          )}
          <div className="w-52 text-right">
            <p className="flex items-baseline justify-end gap-1.5">
              <span
                ref={(node) => {
                  numbers.current.speed = node;
                }}
                className="figure text-6xl leading-none font-semibold"
              >
                0
              </span>
              <span className="text-sm text-text-2">km/h</span>
            </p>
            <div className="mt-2 h-1 overflow-hidden rounded-full bg-white/15">
              <span
                aria-hidden
                ref={(node) => {
                  numbers.current.bar = node;
                }}
                className="block h-full w-0 rounded-full bg-[#12a5b5]"
              />
            </div>
            <p className="mt-1 text-sm text-text-2">
              <span
                ref={(node) => {
                  numbers.current.push = node;
                }}
                className="tabular text-foreground"
              >
                0.0
              </span>{" "}
              g
            </p>
          </div>
        </div>
        <div className="pointer-events-auto space-y-2 rounded-xl bg-popover/90 p-2 shadow-float">
          <div className="relative mx-2 h-5">
            {ghost && (
              <span
                aria-hidden
                ref={(node) => {
                  numbers.current.rival = node;
                }}
                className="pointer-events-none absolute top-0 z-10 h-5 w-1 -translate-x-1/2 rounded-full bg-[#7fb0ff]"
              />
            )}
            <span
              aria-hidden
              ref={(node) => {
                numbers.current.marker = node;
              }}
              className="pointer-events-none absolute top-0 z-10 h-5 w-1 -translate-x-1/2 rounded-full bg-[#12a5b5]"
            />
            <Slider
              aria-label="Race time"
              className="absolute inset-0 [&_[data-slot=slider-thumb]]:opacity-0 [&_[data-slot=slider-thumb]]:focus-visible:opacity-100"
              min={0}
              max={Math.max(endTime, 0.001)}
              step={0.002}
              value={[Math.min(cursor, endTime)]}
              onValueChange={(next: number[]) => next[0] !== undefined && jump(next[0])}
            />
          </div>
          <div className="flex flex-wrap items-center gap-1">
            <IconButton
              className="size-9 bg-foreground text-background hover:bg-foreground/85 hover:text-background"
              disabled={!ready}
              onClick={toggle}
              aria-label={playing ? "Pause" : "Start the race"}
            >
              {playing ? <Pause weight="fill" /> : <Play weight="fill" />}
            </IconButton>
            <IconButton
              className="size-9"
              onClick={() => jump(0)}
              aria-label="Back to the grid"
              title="Back to the grid"
            >
              <ArrowCounterClockwise />
            </IconButton>
            <div role="group" aria-label="Playback speed" className="ml-1 flex">
              {SPEEDS.map((s) => (
                <Choice key={s.value} on={rate === s.value} onClick={() => changeRate(s.value)}>
                  {s.label}
                </Choice>
              ))}
            </div>
            <div role="group" aria-label="Camera" className="ml-auto flex flex-wrap">
              {CAMERAS.map((c) => (
                <Choice key={c.value} on={camera === c.value} onClick={() => setCamera(c.value)}>
                  {c.label}
                </Choice>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Choice({
  on,
  onClick,
  children,
}: {
  on: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className="h-8 rounded-lg px-2.5 text-sm text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring aria-pressed:bg-accent aria-pressed:text-foreground"
    >
      {children}
    </button>
  );
}
