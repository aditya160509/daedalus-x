"use client";

import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import { chartTheme } from "@/components/charts/chartTheme";
import type { LapStyle } from "./format";

export interface Lane {
  title: string;
  /** Share of the height */
  grow: number;
  /** One list per line, in the order of `styles` */
  lines: number[][];
  range?: [number, number];
  steps?: boolean;
}
/** A place along the track worth a line: a corner, or where the gas runs out */
export interface TrackMark {
  at: number;
  name: string;
}
const AXIS = 46;
/** Room above each lane for its name, clear of the lines */
const TITLE = 20;

/** Every channel of every run over the same metres of track, with one cursor through all of them. */
export function LapTraces({
  x,
  lanes,
  marks,
  styles,
  label,
  formatX,
  onCursor,
}: {
  /** Metres along the track */
  x: number[];
  lanes: Lane[];
  marks: TrackMark[];
  styles: LapStyle[];
  label: string;
  formatX: (metres: number) => string;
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
    const total = lanes.reduce((sum, lane) => sum + lane.grow, 0);
    const key = `f1-${Math.random()}`;
    const plots = lanes.map((lane, at) => {
      const last = at === lanes.length - 1;
      const height = () => Math.max(64, ((el.clientHeight - 22) * lane.grow) / total);
      const plot = new uPlot(
        {
          width: Math.max(200, el.clientWidth),
          height: height() + (last ? 22 : 0),
          padding: [TITLE, 16, 0, 0],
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
              values: (_, ticks) => ticks.map(formatX),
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
                for (const corner of marks) {
                  const px = u.valToPos(corner.at, "x", true);
                  if (px < u.bbox.left || px > u.bbox.left + u.bbox.width) continue;
                  ctx.beginPath();
                  ctx.moveTo(px, u.bbox.top);
                  ctx.lineTo(px, u.bbox.top + u.bbox.height);
                  ctx.stroke();
                  if (at === 0 && px - edge > 16 * devicePixelRatio) {
                    ctx.fillText(
                      corner.name,
                      px,
                      u.bbox.top + u.bbox.height - 5 * devicePixelRatio,
                    );
                    edge = px;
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
                ctx.fillText(lane.title, u.bbox.left, u.bbox.top - 7 * devicePixelRatio);
                ctx.restore();
              },
            ],
            setCursor: at === 0 ? [(u) => report.current(u.cursor.idx ?? null)] : [],
          },
        },
        [x, ...lane.lines],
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
  }, [x, lanes, marks, styles, formatX]);

  return (
    <div ref={host} role="img" aria-label={label} className="h-full min-h-0 overflow-hidden" />
  );
}
