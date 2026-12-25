"use client";

import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { chartTheme } from "@/components/charts/useECharts";
import type { LapComparison } from "@/lib/api/f1";
import type { LapStyle } from "./format";

interface Lane {
  title: string;
  /** Share of the height */
  grow: number;
  read: (c: LapComparison, lap: number) => number[];
  range?: [number, number];
  steps?: boolean;
}

const LANES: Lane[] = [
  { title: "Speed, km/h", grow: 3.2, read: (c, i) => c.traces[i].speed },
  { title: "Gap to first lap, s (up is slower)", grow: 1.7, read: (c, i) => c.delta[i] },
  { title: "Throttle, %", grow: 1, read: (c, i) => c.traces[i].throttle, range: [-5, 105] },
  { title: "Brake", grow: 0.7, read: (c, i) => c.traces[i].brake, range: [-8, 108], steps: true },
  { title: "Gear", grow: 1, read: (c, i) => c.traces[i].gear, range: [0.5, 8.5], steps: true },
  { title: "Cornering, g (left is up)", grow: 1.2, read: (c, i) => c.traces[i].lat_g },
  { title: "Speeding up and braking, g", grow: 1.2, read: (c, i) => c.traces[i].long_g },
];
const AXIS = 46;

/** Every channel of every lap over the same metres of track, with one cursor through all of them. */
export function LapTraces({
  data,
  styles,
  onCursor,
}: {
  data: LapComparison;
  styles: LapStyle[];
  /** Index of the sample under the pointer, or null when it leaves */
  onCursor: (index: number | null) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const report = useRef(onCursor);
  useEffect(() => {
    report.current = onCursor;
  }, [onCursor]);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const theme = chartTheme();
    const total = LANES.reduce((sum, lane) => sum + lane.grow, 0);
    const key = `f1-${Math.random()}`;
    const plots = LANES.map((lane, at) => {
      const last = at === LANES.length - 1;
      const height = () => Math.max(46, ((el.clientHeight - 22) * lane.grow) / total);
      const plot = new uPlot(
        {
          width: Math.max(200, el.clientWidth),
          height: height() + (last ? 22 : 0),
          padding: [6, 8, 0, 0],
          legend: { show: false },
          cursor: {
            sync: { key, scales: ["x", null] },
            drag: { x: true, y: false },
            points: { size: 5 },
            y: false,
          },
          scales: { x: { time: false }, ...(lane.range && { y: { range: lane.range } }) },
          axes: [
            {
              show: last,
              size: 22,
              stroke: theme.muted,
              font: "11px Inter",
              grid: { show: false },
              ticks: { show: false },
              values: (_, ticks) => ticks.map((v) => `${(v / 1000).toFixed(1)} km`),
            },
            {
              size: AXIS,
              stroke: theme.muted,
              font: "11px Inter",
              grid: { stroke: theme.line, width: 1 },
              ticks: { show: false },
              space: 26,
            },
          ],
          series: [
            {},
            ...styles.map((style) => ({
              label: style.label,
              stroke: style.colour,
              width: 1.6,
              dash: style.dashed ? [5, 3] : undefined,
              points: { show: false },
              pxAlign: 0,
              ...(lane.steps &&
                uPlot.paths.stepped && { paths: uPlot.paths.stepped({ align: 1 }) }),
            })),
          ],
          hooks: {
            drawClear: [
              (u) => {
                // Corner lines behind the traces, named on the top lane.
                const { ctx } = u;
                ctx.save();
                ctx.strokeStyle = theme.line;
                ctx.fillStyle = theme.muted;
                ctx.font = `${10 * devicePixelRatio}px Inter`;
                ctx.textAlign = "center";
                let edge = -Infinity;
                for (const corner of data.corners) {
                  const x = u.valToPos(corner.s, "x", true);
                  if (x < u.bbox.left || x > u.bbox.left + u.bbox.width) continue;
                  ctx.beginPath();
                  ctx.moveTo(x, u.bbox.top);
                  ctx.lineTo(x, u.bbox.top + u.bbox.height);
                  ctx.stroke();
                  if (at === 0 && x - edge > 16 * devicePixelRatio) {
                    ctx.fillText(corner.name, x, u.bbox.top + u.bbox.height - 5 * devicePixelRatio);
                    edge = x;
                  }
                }
                ctx.restore();
              },
            ],
            draw: [
              (u) => {
                const { ctx } = u;
                ctx.save();
                ctx.fillStyle = theme.muted;
                ctx.font = `${11 * devicePixelRatio}px Inter`;
                ctx.textAlign = "left";
                ctx.textBaseline = "alphabetic";
                ctx.fillText(
                  lane.title,
                  u.bbox.left + 6 * devicePixelRatio,
                  u.bbox.top + 11 * devicePixelRatio,
                );
                ctx.restore();
              },
            ],
            setCursor: at === 0 ? [(u) => report.current(u.cursor.idx ?? null)] : [],
          },
        },
        [data.s, ...styles.map((_, i) => lane.read(data, i))],
        el,
      );
      return { plot, height, last };
    });
    const resize = new ResizeObserver(() => {
      for (const { plot, height, last } of plots)
        plot.setSize({ width: Math.max(200, el.clientWidth), height: height() + (last ? 22 : 0) });
    });
    resize.observe(el);
    return () => {
      resize.disconnect();
      for (const { plot } of plots) plot.destroy();
    };
  }, [data, styles]);

  return (
    <div
      ref={host}
      role="img"
      aria-label={`Speed, gap, pedals, gear and g-force of ${styles.map((s) => s.label).join(", ")} along the lap`}
      className="h-full min-h-0 overflow-hidden"
    />
  );
}
