"use client";

import { useMemo } from "react";
import type { LapComparison } from "@/lib/api/f1";
import { sample } from "@/lib/colormap";
import type { LapStyle } from "./format";

export type MapView = "owner" | "speed" | "gear" | "height";
const SIZE = 1000;
const PAD = 70;

const rgb = (t: number) =>
  `rgb(${sample("turbo", 0.08 + 0.84 * t)
    .map((c) => Math.round(c * 255))
    .join(" ")})`;

/** The circuit from above, painted by who is fastest, how fast, in which gear or how high. */
export function CircuitMap({
  data,
  styles,
  view,
  index,
}: {
  data: LapComparison;
  styles: LapStyle[];
  view: MapView;
  index: number | null;
}) {
  const shape = useMemo(() => {
    const { x, y } = data;
    // Turn the circuit so its long side lies flat: it fills the panel better.
    const n = x.length;
    const mx = x.reduce((a, b) => a + b, 0) / n;
    const my = y.reduce((a, b) => a + b, 0) / n;
    let xx = 0;
    let yy = 0;
    let xy = 0;
    for (let i = 0; i < n; i++) {
      xx += (x[i] - mx) ** 2;
      yy += (y[i] - my) ** 2;
      xy += (x[i] - mx) * (y[i] - my);
    }
    const turn = -0.5 * Math.atan2(2 * xy, xx - yy);
    const c = Math.cos(turn);
    const s = Math.sin(turn);
    const px = x.map((v, i) => (v - mx) * c - (y[i] - my) * s);
    const py = x.map((v, i) => -((v - mx) * s + (y[i] - my) * c));
    const [x0, x1] = [Math.min(...px), Math.max(...px)];
    const [y0, y1] = [Math.min(...py), Math.max(...py)];
    const scale = (SIZE - 2 * PAD) / (x1 - x0);
    return {
      points: px.map((v, i) => [(v - x0) * scale + PAD, (py[i] - y0) * scale + PAD] as const),
      height: (y1 - y0) * scale + 2 * PAD,
    };
  }, [data]);

  const pieces = useMemo(() => {
    const path = (a: number, b: number) =>
      shape.points
        .slice(a, b + 1)
        .map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`)
        .join("");
    if (view === "owner") {
      const { edges, owner } = data.mini_sectors;
      return owner.map((o, i) => ({
        d: path(edges[i], edges[i + 1]),
        colour: styles[o]?.colour ?? "#888",
      }));
    }
    const values =
      view === "speed" ? data.traces[0].speed : view === "gear" ? data.traces[0].gear : data.z;
    const low = Math.min(...values);
    const span = Math.max(...values) - low || 1;
    const out = [];
    for (let i = 0; i < values.length - 1; i += 4)
      out.push({
        d: path(i, Math.min(i + 4, values.length - 1)),
        colour: rgb((values[i] - low) / span),
      });
    return out;
  }, [data, shape, styles, view]);

  const outline = useMemo(
    () =>
      shape.points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("") +
      "Z",
    [shape],
  );
  // Where each car is when the first one reaches the cursor
  const cars = useMemo(() => {
    if (index == null) return [];
    const now = data.traces[0].t[index];
    return data.traces.map((trace) => {
      let i = Math.min(index, trace.t.length - 1);
      while (i > 0 && trace.t[i] > now) i--;
      while (i < trace.t.length - 1 && trace.t[i + 1] <= now) i++;
      return shape.points[
        Math.min(
          shape.points.length - 1,
          Math.round((i / (trace.t.length - 1)) * (shape.points.length - 1)),
        )
      ];
    });
  }, [data, index, shape]);

  const step = data.s[1] - data.s[0];
  return (
    <svg
      viewBox={`0 0 ${SIZE} ${shape.height}`}
      className="h-full w-full"
      role="img"
      aria-label={`Map of ${data.circuit}`}
    >
      <path
        d={outline}
        fill="none"
        stroke="var(--surface-3)"
        strokeWidth={26}
        strokeLinejoin="round"
      />
      {pieces.map((p, i) => (
        <path
          key={i}
          d={p.d}
          fill="none"
          stroke={p.colour}
          strokeWidth={13}
          strokeLinecap="round"
        />
      ))}
      {data.corners.map((corner) => {
        const i = Math.min(shape.points.length - 2, Math.max(1, Math.round(corner.s / step)));
        const [x, y] = shape.points[i];
        const [ax, ay] = shape.points[i - 1];
        const [bx, by] = shape.points[i + 1];
        const l = Math.hypot(bx - ax, by - ay) || 1;
        // Outside of the bend
        const before = shape.points[Math.max(0, i - 8)];
        const after = shape.points[Math.min(shape.points.length - 1, i + 8)];
        const side =
          (x - (before[0] + after[0]) / 2) * -(by - ay) +
            (y - (before[1] + after[1]) / 2) * (bx - ax) >=
          0
            ? 1
            : -1;
        return (
          <text
            key={`${corner.name}-${corner.s}`}
            x={x - (side * (by - ay) * 36) / l}
            y={y + (side * (bx - ax) * 36) / l}
            textAnchor="middle"
            dominantBaseline="central"
            className="fill-muted-foreground text-[24px] tabular"
          >
            {corner.name}
          </text>
        );
      })}
      {cars.map(([x, y], i) => (
        <circle
          key={i}
          cx={x}
          cy={y}
          r={13}
          fill={styles[i]?.colour}
          stroke="var(--card)"
          strokeWidth={5}
        />
      ))}
    </svg>
  );
}
