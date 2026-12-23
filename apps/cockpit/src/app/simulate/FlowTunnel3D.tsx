"use client";

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { IconButton } from "@/components/ui/primitives";
import { Slider } from "@/components/ui/slider";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import {
  VelocityMeta,
  VizMeta,
  velocityMetaUrl,
  velocityTextureUrl,
  vizBinUrl,
  vizMetaUrl,
} from "@/lib/api/viz";
import { designGlbUrl, listDesigns } from "@/lib/api/design";
import { sample } from "@/lib/colormap";
import { createPersistedStore } from "@/lib/persistedStore";
import type {
  RakeShape,
  Tunnel,
  TunnelInput,
  TunnelSettings,
  TunnelView,
} from "@/scene/tunnel/createTunnel";
import {
  ArrowsInSimple,
  ArrowsOutSimple,
  Camera,
  Cloud,
  Drop,
  type Icon,
  Info,
  Pause,
  Play,
  Scan,
  SlidersHorizontal,
  Spiral,
  Waves,
  WarningCircle,
} from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";

const DEFAULTS: TunnelSettings = {
  smoke: true,
  smokeAmount: 1,
  smokeBySpeed: false,
  streamlines: false,
  pressure: false,
  vortices: false,
  laser: false,
  laserAt: -1,
  rake: "rake",
  rakeY: 0,
  rakeZ: 0.03,
  slowdown: 0.7,
  paused: false,
};

const settingsStore = createPersistedStore<TunnelSettings>({
  key: "daedalus:tunnel",
  decode: (raw) => {
    try {
      return { ...DEFAULTS, ...(JSON.parse(raw) as Partial<TunnelSettings>), paused: false };
    } catch {
      return DEFAULTS;
    }
  },
  encode: JSON.stringify,
  fallback: DEFAULTS,
});

const SPEED_STOPS = Array.from(
  { length: 9 },
  (_, i) =>
    `rgb(${sample("turbo", i / 8)
      .map((c) => Math.round(255 * c))
      .join(" ")})`,
);
const PRESSURE_STOPS = ["#5cc4ff", "#1f5fd0", "#3c3f45", "#c23b22", "#ffc04a"];

const VIEWS: { id: TunnelView; label: string }[] = [
  { id: "hero", label: "Tunnel" },
  { id: "side", label: "Side" },
  { id: "front", label: "Front" },
  { id: "top", label: "Top" },
  { id: "nose", label: "Nose" },
  { id: "wake", label: "Wake" },
];
const LAYERS: {
  id: "smoke" | "streamlines" | "pressure" | "vortices" | "laser";
  label: string;
  icon: Icon;
}[] = [
  { id: "smoke", label: "Smoke", icon: Cloud },
  { id: "streamlines", label: "Streamlines", icon: Waves },
  { id: "pressure", label: "Pressure", icon: Drop },
  { id: "vortices", label: "Vortices", icon: Spiral },
  { id: "laser", label: "Laser sheet", icon: Scan },
];
const RAKES: { value: RakeShape; label: string }[] = [
  { value: "wand", label: "Wand" },
  { value: "rake", label: "Rake" },
  { value: "curtain", label: "Curtain" },
  { value: "grid", label: "Grid" },
];

async function loadRun(runId: string, signal: AbortSignal): Promise<TunnelInput> {
  const get = async (url: string) => {
    const response = await fetch(url, { cache: "no-cache", signal });
    if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
    return response;
  };
  // The metadata request builds the velocity file, so it goes before the file itself.
  const velocity = VelocityMeta.parse(await (await get(velocityMetaUrl(runId))).json());
  const [viz, bin, velocityData] = await Promise.all([
    get(vizMetaUrl(runId)).then(async (r) => VizMeta.parse(await r.json())),
    get(vizBinUrl(runId)).then((r) => r.arrayBuffer()),
    get(velocityTextureUrl(runId)).then((r) => r.arrayBuffer()),
  ]);
  // Runs do not name their design, so match the car by its exact outer size.
  const designs = await listDesigns().catch(() => []);
  const same = designs.find(
    (d) =>
      Math.abs(d.length_m - viz.car.length_m) < 1e-6 &&
      Math.abs(d.width_m - viz.car.width_m) < 1e-6 &&
      Math.abs(d.height_m - viz.car.height_m) < 1e-6,
  );
  return {
    viz,
    bin,
    velocity,
    velocityData,
    cadUrl: same ? designGlbUrl(same.design_id) : null,
  };
}

/** The wind tunnel: the solved air around the car, flown as smoke, lines, light and pressure. */
export function FlowTunnel3D({
  runId,
  acceptance,
  speed,
}: {
  runId: string;
  acceptance: string;
  speed: number;
}) {
  const root = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const tunnel = useRef<Tunnel | null>(null);
  const settings = settingsStore.useValue();
  const latest = useRef(settings);
  const [state, setState] = useState<{ ready: boolean; error: string | null; range: number }>({
    ready: false,
    error: null,
    range: 0.6,
  });
  const [view, setView] = useState<TunnelView>("hero");
  const [inspector, setInspector] = useState(false);
  const [full, setFull] = useState(false);
  // Kept in a ref too, so two quick presses add up instead of the second undoing the first.
  const set = (change: Partial<TunnelSettings>) => {
    latest.current = { ...latest.current, ...change };
    settingsStore.write(latest.current);
  };

  useEffect(() => {
    tunnel.current?.apply(settings);
  }, [settings]);

  useEffect(() => {
    const controller = new AbortController();
    const element = canvas.current;
    if (!element) return undefined;
    let made: Tunnel | null = null;
    void (async () => {
      try {
        const [input, { createTunnel }] = await Promise.all([
          loadRun(runId, controller.signal),
          import("@/scene/tunnel/createTunnel"),
        ]);
        if (controller.signal.aborted) return;
        made = await createTunnel(element, input);
        if (controller.signal.aborted) {
          made.dispose();
          return;
        }
        tunnel.current = made;
        made.apply(latest.current);
        const [low, high] = input.viz.layers.surface.range;
        setState({ ready: true, error: null, range: Math.max(Math.abs(low), Math.abs(high)) });
      } catch (cause) {
        if (controller.signal.aborted) return;
        const message = cause instanceof Error ? cause.message : String(cause);
        setState((now) => ({ ...now, error: message }));
      }
    })();
    return () => {
      controller.abort();
      tunnel.current = null;
      made?.dispose();
    };
  }, [runId]);

  useEffect(() => {
    const on = () => setFull(document.fullscreenElement === root.current);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);

  const save = async () => {
    const blob = await tunnel.current?.snapshot();
    if (!blob) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `wind-tunnel-${runId}.png`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30_000);
  };

  const slow = (settings.slowdown * speed) / 0.2146;
  const coloursSpeed =
    settings.streamlines ||
    settings.vortices ||
    settings.laser ||
    (settings.smoke && settings.smokeBySpeed);

  return (
    <div ref={root} className="relative h-full overflow-hidden rounded-b-xl bg-black">
      {/* A canvas keeps its GPU context for life, so a new run gets a new element. */}
      <canvas
        key={runId}
        ref={canvas}
        aria-label="Wind tunnel with the solved air flow around the car"
        className={`absolute inset-0 size-full touch-none transition-opacity duration-700 ${state.ready ? "opacity-100" : "opacity-0"}`}
      />
      {!state.ready && (
        <div className="absolute inset-0 grid place-items-center text-sm text-muted-foreground">
          {state.error ? (
            <p role="alert" className="flex max-w-md items-start gap-2 text-destructive">
              <WarningCircle className="mt-0.5 size-4 shrink-0" /> The tunnel could not start:{" "}
              {state.error}
            </p>
          ) : (
            <p className="animate-pulse">Starting the fan</p>
          )}
        </div>
      )}

      <div className="pointer-events-none absolute inset-x-4 top-3 flex items-start justify-between gap-4">
        <div className="pointer-events-auto flex h-10 items-center gap-2 rounded-lg bg-popover/85 px-3 text-sm">
          <span className="figure text-xl font-semibold">{speed.toFixed(0)}</span>
          <span className="text-text-2">m/s</span>
          <Tooltip>
            <TooltipTrigger asChild>
              <button
                type="button"
                aria-label="What this view shows"
                className="rounded text-text-2 hover:text-foreground"
              >
                <Info className="size-4" />
              </button>
            </TooltipTrigger>
            <TooltipContent side="bottom" className="max-w-80">
              Paths, colours and pressure come from the CFD run {runId} (steady mean flow). Air is
              slowed about {slow.toFixed(0)} times. The fine curl in slow air is added for looks; a
              steady solver does not resolve it.
            </TooltipContent>
          </Tooltip>
          {acceptance !== "accepted" && (
            <span className="rounded-md bg-risk/15 px-2 py-0.5 text-xs text-risk">
              Preview, not evidence
            </span>
          )}
        </div>
        <div className="pointer-events-auto flex rounded-lg bg-popover/85 p-0.5">
          <IconButton
            aria-label="Tunnel settings"
            title="Settings"
            aria-pressed={inspector}
            onClick={() => setInspector((v) => !v)}
          >
            <SlidersHorizontal />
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

      {inspector && (
        <aside
          aria-label="Tunnel settings"
          className="absolute top-14 right-4 w-64 space-y-4 rounded-panel bg-popover/95 p-4 text-sm shadow-float"
        >
          <div className="space-y-2">
            <p className="font-medium">Smoke rake</p>
            <ToggleGroup
              aria-label="Smoke rake shape"
              value={[settings.rake]}
              onValueChange={(next) => {
                const picked = next.find((value) => value !== settings.rake);
                if (picked) set({ rake: picked as RakeShape });
              }}
              className="w-full"
            >
              {RAKES.map((rake) => (
                <ToggleGroupItem
                  key={rake.value}
                  value={rake.value}
                  className="h-7 flex-1 rounded-md px-0 text-xs"
                >
                  {rake.label}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </div>
          <Field
            label="Height"
            value={`${(settings.rakeZ * 1000).toFixed(0)} mm`}
            min={2}
            max={90}
            step={1}
            at={settings.rakeZ * 1000}
            onChange={(v) => set({ rakeZ: v / 1000 })}
          />
          <Field
            label="Side"
            value={`${(settings.rakeY * 1000).toFixed(0)} mm`}
            min={-60}
            max={60}
            step={1}
            at={settings.rakeY * 1000}
            onChange={(v) => set({ rakeY: v / 1000 })}
          />
          <Field
            label="Smoke density"
            value={`${Math.round(settings.smokeAmount * 100)}%`}
            min={0.2}
            max={2.5}
            step={0.05}
            at={settings.smokeAmount}
            onChange={(v) => set({ smokeAmount: v })}
          />
          <Field
            label="Slow motion"
            value={`${slow.toFixed(0)}×`}
            min={0.2}
            max={3}
            step={0.05}
            at={settings.slowdown}
            onChange={(v) => set({ slowdown: v })}
          />
          <label className="flex items-center justify-between gap-2">
            Colour smoke by speed
            <input
              type="checkbox"
              checked={settings.smokeBySpeed}
              onChange={(e) => set({ smokeBySpeed: e.target.checked })}
            />
          </label>
          {settings.laser && (
            <>
              <label className="flex items-center justify-between gap-2">
                Sweep the laser
                <input
                  type="checkbox"
                  checked={settings.laserAt < 0}
                  onChange={(e) => set({ laserAt: e.target.checked ? -1 : 0.9 })}
                />
              </label>
              {settings.laserAt >= 0 && (
                <Field
                  label="Laser position"
                  value={`${Math.round(settings.laserAt * 100)}% of car`}
                  min={0}
                  max={2.6}
                  step={0.01}
                  at={settings.laserAt}
                  onChange={(v) => set({ laserAt: v })}
                />
              )}
            </>
          )}
        </aside>
      )}

      <div className="pointer-events-none absolute inset-x-4 bottom-4 flex flex-col items-center gap-3">
        <div className="flex flex-wrap justify-center gap-6">
          {coloursSpeed && (
            <Legend
              stops={SPEED_STOPS}
              label="Air speed"
              low={(0.3 * speed).toFixed(0)}
              high={`${(1.4 * speed).toFixed(0)} m/s`}
            />
          )}
          {settings.pressure && (
            <Legend
              stops={PRESSURE_STOPS}
              label="Pressure"
              low={`−${state.range.toFixed(1)}`}
              high={`+${state.range.toFixed(1)} Cp`}
            />
          )}
        </div>
        <div className="pointer-events-auto flex max-w-full items-center gap-1 overflow-x-auto rounded-xl bg-popover/90 p-1.5 shadow-float">
          <IconButton
            className="size-8"
            aria-label={settings.paused ? "Start the air" : "Stop the air"}
            title={settings.paused ? "Start the air" : "Stop the air"}
            onClick={() => set({ paused: !settings.paused })}
          >
            {settings.paused ? <Play weight="fill" /> : <Pause weight="fill" />}
          </IconButton>
          <span aria-hidden className="mx-1 h-5 w-px bg-border" />
          {LAYERS.map(({ id, label, icon: Glyph }) => (
            <button
              key={id}
              type="button"
              aria-pressed={settings[id]}
              onClick={() => set({ [id]: !settings[id] })}
              className="flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-sm text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring aria-pressed:bg-primary aria-pressed:text-primary-foreground"
            >
              <Glyph className="size-4" weight={settings[id] ? "fill" : "regular"} /> {label}
            </button>
          ))}
          <span aria-hidden className="mx-1 h-5 w-px bg-border" />
          {VIEWS.map(({ id, label }) => (
            <button
              key={id}
              type="button"
              aria-pressed={view === id}
              onClick={() => {
                setView(id);
                tunnel.current?.view(id);
              }}
              className="h-8 shrink-0 rounded-lg px-2.5 text-sm text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring aria-pressed:bg-accent aria-pressed:text-foreground"
            >
              {label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function Field({
  label,
  value,
  at,
  onChange,
  ...range
}: {
  label: string;
  value: string;
  at: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
}) {
  return (
    <div className="space-y-2">
      <div className="flex justify-between">
        <span>{label}</span>
        <span className="tabular text-text-2">{value}</span>
      </div>
      <Slider
        aria-label={label}
        {...range}
        value={[at]}
        onValueChange={(next: number[]) => next[0] !== undefined && onChange(next[0])}
      />
    </div>
  );
}

function Legend({
  stops,
  label,
  low,
  high,
}: {
  stops: readonly string[];
  label: string;
  low: string;
  high: string;
}) {
  return (
    <div className="flex items-center gap-2 rounded-lg bg-popover/85 px-3 py-1.5 text-xs text-text-2">
      <span className="text-foreground">{label}</span>
      <span className="tabular">{low}</span>
      <span
        aria-hidden
        className="h-1.5 w-32 rounded-full"
        style={{ background: `linear-gradient(to right, ${stops.join(",")})` }}
      />
      <span className="tabular">{high}</span>
    </div>
  );
}
