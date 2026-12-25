"use client";

import { useEffect, useMemo, useRef } from "react";
import type { RunAnalysis } from "@/lib/api/race";
import { sample } from "@/lib/colormap";
import type { LapStyle } from "./format";

const W = 420;
const css = (rgb: [number, number, number]) =>
  `rgb(${rgb.map((c) => Math.round(c * 255)).join(" ")})`;
const tick = "fill-muted-foreground text-[11px] tabular";

export type TrackView = "owner" | "speed" | "value";

/** The 20 m straight, painted by what matters, with every version where it is at the cursor. */
export function TrackStrip({
  data,
  styles,
  view,
  index,
}: {
  data: RunAnalysis;
  styles: LapStyle[];
  view: TrackView;
  index: number | null;
}) {
  const length = data.s[data.s.length - 1];
  const px = (m: number) => 16 + (m / length) * (W - 32);
  const top = 26;
  const lane = 26;
  const road = data.runs.length * lane + 12;
  const cells = useMemo(() => {
    if (view === "owner")
      return data.mini_sectors.owner.map((o, i) => ({
        a: data.s[data.mini_sectors.edges[i]],
        b: data.s[data.mini_sectors.edges[i + 1]],
        fill: styles[o]?.colour ?? "#888",
      }));
    const step = view === "speed" ? length / 80 : data.force_value.middle_m[0] * 2;
    const read =
      view === "speed"
        ? Array.from(
            { length: 80 },
            (_, i) => data.runs[0].speed[Math.round(((i + 0.5) / 80) * (data.s.length - 1))],
          )
        : data.force_value.ms_per_metre;
    const high = Math.max(...read);
    return read.map((v, i) => ({
      a: i * step,
      b: (i + 1) * step,
      fill: css(sample("turbo", 0.08 + (0.84 * v) / high)),
    }));
  }, [data, length, styles, view]);
  const at = index ?? data.s.length - 1;
  const now = data.runs[0].t[at];
  return (
    <svg
      viewBox={`0 0 ${W} ${top + road + 30}`}
      className="w-full"
      role="img"
      aria-label="Our 20 metre track"
    >
      {cells.map((c, i) => (
        <rect
          key={i}
          x={px(c.a)}
          y={top - 14}
          width={Math.max(1, px(c.b) - px(c.a) - 1)}
          height={8}
          fill={c.fill}
        />
      ))}
      <rect x={16} y={top} width={W - 32} height={road} rx={6} className="fill-surface-3" />
      {data.runs.map((run, i) => {
        // Where this version is when the first one reaches the cursor
        let k = run.t.findIndex((t) => t > now);
        if (k < 0) k = data.s.length;
        const y = top + 6 + i * lane + lane / 2;
        return (
          <g key={i}>
            <line x1={16} x2={W - 16} y1={y} y2={y} stroke="var(--border)" strokeDasharray="4 6" />
            <Car x={px(data.s[Math.max(0, k - 1)])} y={y} colour={styles[i].colour} />
          </g>
        );
      })}
      {Array.from({ length: 5 }, (_, i) => (length / 4) * i).map((m) => (
        <text
          key={m}
          x={px(m)}
          y={top + road + 20}
          textAnchor={m === 0 ? "start" : m === length ? "end" : "middle"}
          className={tick}
        >
          {m} m
        </text>
      ))}
    </svg>
  );
}

function Car({ x, y, colour }: { x: number; y: number; colour: string }) {
  return (
    <g transform={`translate(${Math.max(x, 48)} ${y})`}>
      <path d="M0 0 L-10 -2.5 L-20 -4 L-31 -3.5 L-31 3.5 L-20 4 L-10 2.5 Z" fill={colour} />
      <path d="M-7 -8 h3 v16 h-3 z M-32 -8 h3 v16 h-3 z" fill={colour} />
      <path
        d="M-13 -9 h6 v4 h-6 z M-13 5 h6 v4 h-6 z M-29 -9 h6 v4 h-6 z M-29 5 h6 v4 h-6 z"
        fill="#0a0a0a"
      />
    </g>
  );
}

/** Bars for what saving a little force is worth, metre by metre. */
export function ForceValue({ data }: { data: RunAnalysis["force_value"] }) {
  const high = Math.max(...data.ms_per_metre);
  const H = 190;
  const bar = (W - 60) / data.middle_m.length;
  return (
    <svg
      viewBox={`0 0 ${W} ${H + 30}`}
      className="w-full"
      role="img"
      aria-label="Milliseconds won per metre by removing 0.01 newton of resistance there"
    >
      {[0.5, 1].map((f) => (
        <g key={f}>
          <line
            x1={48}
            x2={W - 8}
            y1={H - f * (H - 16)}
            y2={H - f * (H - 16)}
            stroke="var(--border)"
          />
          <text x={42} y={H - f * (H - 16) + 4} textAnchor="end" className={tick}>
            {(f * high).toFixed(2)}
          </text>
        </g>
      ))}
      {data.ms_per_metre.map((v, i) => (
        <rect
          key={i}
          x={50 + i * bar}
          y={H - (v / high) * (H - 16)}
          width={bar - 3}
          height={(v / high) * (H - 16)}
          rx={2}
          fill={css(sample("turbo", 0.08 + (0.84 * v) / high))}
        >
          <title>{`${data.middle_m[i]} m: ${v.toFixed(3)} ms per metre`}</title>
        </rect>
      ))}
      {data.middle_m.map((m, i) =>
        i % 4 === 0 ? (
          <text key={m} x={50 + (i + 0.5) * bar} y={H + 20} textAnchor="middle" className={tick}>
            {m} m
          </text>
        ) : null,
      )}
    </svg>
  );
}

export const ENERGY = [
  { key: "e_drag", total: "drag", name: "Pushing air", colour: "#5aa8ff" },
  { key: "e_rolling", total: "rolling", name: "Friction", colour: "#f0705a" },
  { key: "e_wheels", total: "wheels", name: "Spinning wheels", colour: "#e0b85c" },
  { key: "e_car", total: "speed", name: "Speed of the car", colour: "#3ccf91" },
] as const;

/** Where the gas's energy is, all along the track. */
export function EnergyFlow({ data, run }: { data: RunAnalysis; run: number }) {
  const r = data.runs[run];
  const H = 190;
  const high = Math.max(...r.e_gas);
  const length = data.s[data.s.length - 1];
  const px = (i: number) => 48 + (data.s[i] / length) * (W - 56);
  const py = (v: number) => H - (v / high) * (H - 14);
  const base = data.s.map(() => 0);
  const areas = ENERGY.map((e) => {
    const low = [...base];
    r[e.key].forEach((v, i) => (base[i] += v));
    const up = base.map((v, i) => `${px(i).toFixed(1)} ${py(v).toFixed(1)}`);
    const down = low.map((v, i) => `${px(i).toFixed(1)} ${py(v).toFixed(1)}`).toReversed();
    return { ...e, d: `M${[...up, ...down].join("L")}Z` };
  });
  return (
    <svg
      viewBox={`0 0 ${W} ${H + 30}`}
      className="w-full"
      role="img"
      aria-label="Energy along the track by where it went"
    >
      {areas.map((a) => (
        <path key={a.key} d={a.d} fill={a.colour} opacity={0.85} />
      ))}
      {[0.5, 1].map((f) => (
        <text key={f} x={42} y={py(f * high) + 5} textAnchor="end" className={tick}>
          {(f * high).toFixed(0)} J
        </text>
      ))}
      {[0, 0.25, 0.5, 0.75, 1].map((f) => (
        <text
          key={f}
          x={48 + f * (W - 56)}
          y={H + 20}
          textAnchor={f === 0 ? "start" : f === 1 ? "end" : "middle"}
          className={tick}
        >
          {f * length} m
        </text>
      ))}
    </svg>
  );
}

/** Race time over mass and drag, with the line of equal time through the first version. */
export function TradeOff({ data, styles }: { data: RunAnalysis; styles: LapStyle[] }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const { mass_g: mass, cda_cm2: cda, ms, versions } = data.trade_off;
  const known = ms.filter((v): v is number => v != null);
  const low = Math.min(...known);
  const high = Math.max(...known);
  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext("2d");
    if (!el || !ctx) return;
    const image = ctx.createImageData(mass.length, cda.length);
    ms.forEach((v, n) => {
      const row = cda.length - 1 - Math.floor(n / mass.length);
      const i = 4 * (row * mass.length + (n % mass.length));
      const c = v == null ? [0.1, 0.1, 0.1] : sample("viridis", 1 - (v - low) / (high - low));
      image.data.set([...c.map((x) => Math.round(x * 215)), 255], i);
    });
    ctx.putImageData(image, 0, 0);
  }, [ms, mass, cda, low, high]);
  const H = 300;
  const box = { x: 52, y: 8, w: W - 60, h: H - 16 };
  const px = (m: number) => box.x + ((m - mass[0]) / (mass[mass.length - 1] - mass[0])) * box.w;
  const py = (a: number) => box.y + box.h - ((a - cda[0]) / (cda[cda.length - 1] - cda[0])) * box.h;
  const lines = useMemo(() => {
    const ours = 1000 * data.runs[0].time_s;
    return [-50, 0, 50].map((shift) => {
      const target = ours + shift;
      const points: string[] = [];
      mass.forEach((m, c) => {
        for (let r = 0; r < cda.length - 1; r++) {
          const a = ms[r * mass.length + c];
          const b = ms[(r + 1) * mass.length + c];
          if (a == null || b == null || a > target || b < target) continue;
          points.push(
            `${px(m).toFixed(1)} ${py(cda[r] + ((target - a) / (b - a || 1)) * (cda[r + 1] - cda[r])).toFixed(1)}`,
          );
          return;
        }
      });
      return { shift, points };
    });
    // px and py only depend on the grid
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, mass, cda, ms]);
  return (
    <div className="relative">
      <canvas
        ref={canvas}
        width={mass.length}
        height={cda.length}
        className="absolute rounded-sm"
        style={{
          left: `${(100 * box.x) / W}%`,
          top: `${(100 * box.y) / (H + 36)}%`,
          width: `${(100 * box.w) / W}%`,
          height: `${(100 * box.h) / (H + 36)}%`,
        }}
      />
      <svg
        viewBox={`0 0 ${W} ${H + 36}`}
        className="relative w-full"
        role="img"
        aria-label="Race time over mass and drag area"
      >
        {lines.map(({ shift, points }) =>
          points.length > 1 ? (
            <g key={shift}>
              <path
                d={`M${points.join("L")}`}
                fill="none"
                stroke="#fff"
                strokeWidth={shift ? 1 : 2.5}
                opacity={shift ? 0.5 : 0.95}
              />
              <text
                x={Number(points[points.length - 1].split(" ")[0]) - 5}
                y={Number(points[points.length - 1].split(" ")[1]) - 5}
                textAnchor="end"
                className="fill-white text-[10.5px] tabular"
              >
                {shift === 0 ? "same time" : `${shift > 0 ? "+" : "−"}${Math.abs(shift)} ms`}
              </text>
            </g>
          ) : null,
        )}
        <line
          x1={px(50)}
          x2={px(50)}
          y1={box.y}
          y2={box.y + box.h}
          stroke="var(--risk)"
          strokeDasharray="5 4"
        />
        <text x={px(50) + 5} y={box.y + 15} className="fill-risk text-[10.5px]">
          50 g legal minimum
        </text>
        {versions.map((v, i) => (
          <circle
            key={i}
            cx={px(v.mass_g)}
            cy={py(v.cda_cm2)}
            r={7}
            fill={styles[i].colour}
            stroke="#0a0a0a"
            strokeWidth={2.5}
          >
            <title>{`${v.name}: ${v.mass_g.toFixed(1)} g, ${v.cda_cm2.toFixed(2)} cm²`}</title>
          </circle>
        ))}
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <text
              x={box.x - 6}
              y={py(cda[0] + f * (cda[cda.length - 1] - cda[0])) + (f ? 10 : 0)}
              textAnchor="end"
              className={tick}
            >
              {(cda[0] + f * (cda[cda.length - 1] - cda[0])).toFixed(0)}
            </text>
            <text
              x={box.x + f * box.w}
              y={H + 14}
              textAnchor={f === 0 ? "start" : f === 1 ? "end" : "middle"}
              className={tick}
            >
              {(mass[0] + f * (mass[mass.length - 1] - mass[0])).toFixed(0)} g
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}

/** How one race between two versions turns out, over thousands of simulated pairs. */
export function DuelChart({ duel, colour }: { duel: RunAnalysis["duel"][number]; colour: string }) {
  const { edges_ms: edges, counts } = duel.histogram;
  const high = Math.max(...counts);
  const H = 110;
  const span = edges[edges.length - 1] - edges[0] || 1;
  const px = (v: number) => ((v - edges[0]) / span) * W;
  return (
    <svg
      viewBox={`0 0 ${W} ${H + 22}`}
      className="w-full"
      role="img"
      aria-label={`${duel.name} wins ${duel.wins_pct} percent of single races`}
    >
      {counts.map((c, i) => (
        <rect
          key={i}
          x={px(edges[i]) + 1}
          width={W / counts.length - 2}
          y={H - (c / high) * H}
          height={(c / high) * H}
          fill={(edges[i] + edges[i + 1]) / 2 > 0 ? colour : "var(--surface-3)"}
        />
      ))}
      <line x1={px(0)} x2={px(0)} y1={0} y2={H} stroke="var(--foreground)" />
      <text x={px(0)} y={H + 16} textAnchor="middle" className={tick}>
        level
      </text>
      <text x={W} y={H + 16} textAnchor="end" className={tick}>
        {edges[edges.length - 1].toFixed(0)} ms ahead
      </text>
    </svg>
  );
}
