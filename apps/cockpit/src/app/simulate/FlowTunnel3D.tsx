"use client";

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { IconButton } from "@/components/ui/primitives";
import { FloatingPanel } from "@/components/ui/floating-panel";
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
import { HOSTED } from "@/lib/hosted";
import { designGlbUrl, listDesigns } from "@/lib/api/design";
import { sample } from "@/lib/colormap";
import { createPersistedStore } from "@/lib/persistedStore";
import type { PlaneAxis, PlaneField } from "@/scene/tunnel/plane";
import type {
  Probe,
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
  Fire,
  type Icon,
  Info,
  PaintBrush,
  Pause,
  Play,
  Scan,
  SlidersHorizontal,
  Spiral,
  Waves,
  WarningCircle,
} from "@phosphor-icons/react";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

const DEFAULTS: TunnelSettings = {
  smoke: true,
  smokeAmount: 1,
  smokeBySpeed: false,
  streamlines: false,
  pressure: false,
  vortices: false,
  cloud: false,
  paint: false,
  plane: false,
  planeAxis: "x",
  planeField: "speed",
  planeAt: -1,
  lab: false,
  rake: "rake",
  rakeY: 0,
  rakeZ: 0.03,
  slowdown: 0.7,
  paused: false,
};

/** The lab opens on what an aero rake measures: energy left in the air, one slice behind the car. */
const LAB_DEFAULTS: TunnelSettings = {
  ...DEFAULTS,
  lab: true,
  smoke: false,
  pressure: true,
  plane: true,
  planeField: "energy",
  planeAt: 0.47,
};

const store = (key: string, fallback: TunnelSettings) =>
  createPersistedStore<TunnelSettings>({
    key,
    decode: (raw) => {
      try {
        const saved = JSON.parse(raw) as Partial<TunnelSettings>;
        return { ...fallback, ...saved, lab: fallback.lab, paused: false };
      } catch {
        return fallback;
      }
    },
    encode: JSON.stringify,
    fallback,
  });
const tunnelStore = store("daedalus:tunnel", DEFAULTS);
const labStore = store("daedalus:flowlab", LAB_DEFAULTS);

const SPEED_STOPS = Array.from(
  { length: 9 },
  (_, i) =>
    `rgb(${sample("turbo", i / 8)
      .map((c) => Math.round(255 * c))
      .join(" ")})`,
);
// Same colours as scene/tunnel/colors.ts, which is loaded only with the 3D engine.
const PRESSURE_STOPS = ["#5cc4ff", "#1f5fd0", "#3c3f45", "#c23b22", "#ffc04a"];
const SPIN_STOPS = ["#38c0ff", "#30343a", "#ff5fa8"];
const LOSS_STOPS = ["#14061f", "#5b1a86", "#c2316b", "#ff7a2f", "#ffe9a8"];

const NONE: readonly string[] = [];

const FIELDS: { id: PlaneField; label: string; hint: string }[] = [
  { id: "energy", label: "Energy", hint: "How much energy the air has left. Bright means lost." },
  { id: "speed", label: "Speed", hint: "How fast the air moves." },
  { id: "pressure", label: "Pressure", hint: "Red pushes, blue pulls." },
  { id: "swirl", label: "Swirl", hint: "Air moving sideways: where vortices live." },
];
const AXES: { id: PlaneAxis; label: string }[] = [
  { id: "x", label: "Across" },
  { id: "y", label: "Along" },
  { id: "z", label: "Floor" },
];

const VIEWS: { id: TunnelView; label: string }[] = [
  { id: "hero", label: "Tunnel" },
  { id: "side", label: "Side" },
  { id: "front", label: "Front" },
  { id: "top", label: "Top" },
  { id: "nose", label: "Nose" },
  { id: "wake", label: "Wake" },
];
const LAYERS: {
  id: "smoke" | "streamlines" | "pressure" | "paint" | "cloud" | "vortices" | "plane";
  label: string;
  icon: Icon;
}[] = [
  { id: "smoke", label: "Smoke", icon: Cloud },
  { id: "streamlines", label: "Streamlines", icon: Waves },
  { id: "pressure", label: "Pressure", icon: Drop },
  { id: "paint", label: "Flow-vis", icon: PaintBrush },
  { id: "cloud", label: "Wake", icon: Fire },
  { id: "vortices", label: "Vortices", icon: Spiral },
  { id: "plane", label: "Laser", icon: Scan },
];
const RAKES: { value: RakeShape; label: string }[] = [
  { value: "wand", label: "Wand" },
  { value: "rake", label: "Rake" },
  { value: "curtain", label: "Curtain" },
  { value: "grid", label: "Grid" },
];

async function get(url: string, signal: AbortSignal) {
  const response = await fetch(url, { cache: HOSTED ? "default" : "no-cache", signal });
  if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
  return response;
}

async function loadAir(runId: string, signal: AbortSignal) {
  // The metadata request builds the flow file, so it goes before the file itself.
  const velocity = VelocityMeta.parse(await (await get(velocityMetaUrl(runId), signal)).json());
  const [file, { unpackAir }] = await Promise.all([
    get(velocityTextureUrl(runId), signal).then((r) => r.arrayBuffer()),
    import("@/scene/tunnel/packed"),
  ]);
  return { velocity, velocityData: unpackAir(velocity, file) };
}

async function loadRun(runId: string, signal: AbortSignal): Promise<TunnelInput> {
  const [air, viz, designs] = await Promise.all([
    loadAir(runId, signal),
    get(vizMetaUrl(runId), signal).then(async (r) => VizMeta.parse(await r.json())),
    listDesigns().catch(() => []),
  ]);
  // Runs do not name their design, so match the car by its exact outer size.
  const same = designs.find(
    (d) =>
      Math.abs(d.length_m - viz.car.length_m) < 1e-6 &&
      Math.abs(d.width_m - viz.car.width_m) < 1e-6 &&
      Math.abs(d.height_m - viz.car.height_m) < 1e-6,
  );
  return {
    viz,
    skin: async () => {
      const [file, { unpackSkin }] = await Promise.all([
        get(vizBinUrl(runId), signal).then((r) => r.arrayBuffer()),
        import("@/scene/tunnel/packed"),
      ]);
      return unpackSkin(viz, file);
    },
    ...air,
    cadUrl: same ? designGlbUrl(same.design_id) : null,
  };
}

/**
 * The solved air around the car. As the tunnel it is flown as smoke, light, paint and pressure; as
 * the lab it is a plain room with one readable slice that can be compared with another run.
 */
export function FlowTunnel3D({
  runId,
  acceptance,
  speed,
  lab = false,
  runs = NONE,
}: {
  runId: string;
  acceptance: string;
  speed: number;
  lab?: boolean;
  /** Other solved runs the slice can be compared with. */
  runs?: readonly string[];
}) {
  const settingsStore = lab ? labStore : tunnelStore;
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
  const [view, setView] = useState<TunnelView>(lab ? "wake" : "hero");
  const [other, setOther] = useState("");
  const [probe, setProbe] = useState<(Probe & { x: number; y: number }) | null>(null);
  const looking = useRef(0);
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
        if (lab) made.view("wake", 0);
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
  }, [runId, lab]);

  const against = useQuery({
    queryKey: ["flow", other],
    queryFn: ({ signal }) => loadAir(other, signal),
    enabled: other !== "",
    gcTime: 0, // five megabytes per run; the 3D engine keeps its own copy
    staleTime: Infinity,
  });
  useEffect(() => {
    if (state.ready) tunnel.current?.against(other && against.data ? against.data : null);
  }, [other, against.data, state.ready]);

  const comparing = other !== "" && against.data !== undefined;
  const readable = settings.pressure || settings.plane;
  const look = (event: React.PointerEvent) => {
    cancelAnimationFrame(looking.current);
    if (!readable || event.buttons) {
      setProbe(null);
      return;
    }
    const { clientX, clientY } = event;
    looking.current = requestAnimationFrame(() => {
      const box = root.current?.getBoundingClientRect();
      const found = tunnel.current?.probe(clientX, clientY);
      setProbe(found && box ? { ...found, x: clientX - box.left, y: clientY - box.top } : null);
    });
  };
  useEffect(() => () => cancelAnimationFrame(looking.current), []);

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
    (settings.plane && settings.planeField === "speed" && !comparing) ||
    (settings.smoke && settings.smokeBySpeed);

  return (
    <div ref={root} className="relative h-full overflow-hidden rounded-b-xl bg-black">
      {/* A canvas keeps its GPU context for life, so a new run gets a new element. */}
      <canvas
        key={runId}
        ref={canvas}
        onPointerMove={look}
        onPointerLeave={() => {
          cancelAnimationFrame(looking.current);
          setProbe(null);
        }}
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
        <FloatingPanel
          id="tunnel-settings"
          title="Smoke and speed"
          className="top-14 right-4 w-64"
          onClose={() => setInspector(false)}
        >
          <div className="space-y-4 overflow-y-auto px-4 pb-4">
            <div className="space-y-2">
              <p>Smoke shape</p>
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
          </div>
        </FloatingPanel>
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
          {settings.vortices && (
            <Legend
              stops={SPIN_STOPS}
              label="Spin, seen from ahead"
              low="one way"
              high="the other"
            />
          )}
          {other && against.isPending && <Note>Loading {other}…</Note>}
          {other && against.isError && <Note>Could not load {other}</Note>}
          {comparing && settings.plane && (
            <Legend
              stops={PRESSURE_STOPS}
              label={`Change in ${settings.planeField}`}
              low="−0.25"
              high="+0.25"
            />
          )}
          {settings.plane && settings.planeField === "energy" && !comparing && (
            <Legend stops={LOSS_STOPS} label="Energy lost" low="0%" high="100%" />
          )}
          {settings.plane && settings.planeField === "swirl" && !comparing && (
            <Legend
              stops={LOSS_STOPS}
              label="Sideways speed"
              low="0"
              high={`${(0.4 * speed).toFixed(0)} m/s`}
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
        {settings.plane && (
          <div className="pointer-events-auto flex w-full max-w-3xl flex-wrap items-center gap-x-3 gap-y-2 rounded-xl bg-popover/90 p-1.5 pr-4 shadow-float">
            <Choice
              label="What the slice shows"
              options={FIELDS}
              value={settings.planeField}
              onChange={(planeField) => set({ planeField })}
            />
            <Choice
              label="Direction of the slice"
              options={AXES}
              value={settings.planeAxis}
              onChange={(planeAxis) => set({ planeAxis, planeAt: 0.47 })}
            />
            <IconButton
              className="size-8"
              aria-label={settings.planeAt < 0 ? "Hold the slice still" : "Sweep the slice"}
              title={settings.planeAt < 0 ? "Hold the slice still" : "Sweep the slice"}
              onClick={() => set({ planeAt: settings.planeAt < 0 ? 0.47 : -1 })}
            >
              {settings.planeAt < 0 ? <Pause weight="fill" /> : <Play weight="fill" />}
            </IconButton>
            <Slider
              className="min-w-24 flex-1"
              aria-label="Slice position"
              min={0}
              max={1}
              step={0.002}
              value={[Math.max(0, settings.planeAt)]}
              onValueChange={(next: number[]) => next[0] !== undefined && set({ planeAt: next[0] })}
            />
          </div>
        )}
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
          {LAYERS.filter(({ id }) => !lab || id !== "smoke").map(({ id, label, icon: Glyph }) => (
            <button
              key={id}
              type="button"
              aria-pressed={settings[id]}
              onClick={() => set({ [id]: !settings[id] })}
              className="flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-sm text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring aria-pressed:bg-primary aria-pressed:text-primary-foreground"
            >
              <Glyph className="size-4" weight={settings[id] ? "fill" : "regular"} />{" "}
              {lab && id === "plane" ? "Slice" : label}
            </button>
          ))}
          <span aria-hidden className="mx-1 h-5 w-px bg-border" />
          {lab && settings.plane && runs.length > 0 && (
            <select
              aria-label="Compare the slice with another run"
              value={other}
              onChange={(event) => setOther(event.target.value)}
              className="h-8 max-w-44 shrink-0 px-2.5 text-sm"
            >
              <option value="">Compare with…</option>
              {runs.map((run) => (
                <option key={run} value={run}>
                  {run}
                </option>
              ))}
            </select>
          )}
          <select
            aria-label="Camera"
            value={view}
            onChange={(event) => {
              const next = event.target.value as TunnelView;
              setView(next);
              tunnel.current?.view(next);
            }}
            className="h-8 shrink-0 px-2.5 text-sm"
          >
            {VIEWS.map(({ id, label }) => (
              <option key={id} value={id}>
                {label} view
              </option>
            ))}
          </select>
        </div>
      </div>
      {probe && (
        <div
          role="status"
          className="pointer-events-none absolute z-10 rounded-lg bg-popover/95 px-3 py-2 text-xs whitespace-nowrap shadow-float"
          style={{
            left: probe.x,
            top: probe.y,
            transform: `translate(${probe.x > 320 ? "calc(-100% - 14px)" : "14px"}, -50%)`,
          }}
        >
          {probe.speed !== undefined && (
            <p className="tabular text-sm font-medium">{(probe.speed * speed).toFixed(1)} m/s</p>
          )}
          <p className="tabular text-text-2">
            {probe.speed !== undefined
              ? `Energy left ${Math.round((probe.cp + probe.speed ** 2) * 100)}% · `
              : ""}
            Cp {probe.cp.toFixed(2)}
          </p>
          <p className="tabular text-text-3">
            {Math.round(probe.at[0] * 1000)} mm from the nose, {Math.round(probe.at[2] * 1000)} mm
            up
          </p>
        </div>
      )}
    </div>
  );
}

function Choice<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { id: T; label: string; hint?: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="flex shrink-0">
      {options.map((option) => (
        <button
          key={option.id}
          type="button"
          title={option.hint}
          aria-pressed={value === option.id}
          onClick={() => onChange(option.id)}
          className="h-8 rounded-lg px-2.5 text-sm text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring aria-pressed:bg-accent aria-pressed:text-foreground"
        >
          {option.label}
        </button>
      ))}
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

function Note({ children }: { children: React.ReactNode }) {
  return (
    <p role="status" className="rounded-lg bg-popover/85 px-3 py-1.5 text-xs text-text-2">
      {children}
    </p>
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
