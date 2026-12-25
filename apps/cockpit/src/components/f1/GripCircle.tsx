"use client";

import { useEffect, useRef } from "react";
import { chartTheme } from "@/components/charts/useECharts";
import type { LapComparison } from "@/lib/api/f1";
import type { LapStyle } from "./format";

const REACH = 7; // g at the edge

/** The g-g diagram: how much of the tyre each driver uses, all through the lap. */
export function GripCircle({ data, styles }: { data: LapComparison; styles: LapStyle[] }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const el = canvas.current;
    const parent = el?.parentElement;
    if (!el || !parent) return;
    const draw = () => {
      const theme = chartTheme();
      const k = window.devicePixelRatio || 1;
      const [w, h] = [parent.clientWidth, parent.clientHeight];
      el.width = w * k;
      el.height = h * k;
      const ctx = el.getContext("2d");
      if (!ctx) return;
      ctx.scale(k, k);
      const unit = Math.min(w, h) / 2 / REACH - 1;
      ctx.translate(w / 2, h / 2);
      ctx.strokeStyle = theme.lineStrong;
      ctx.fillStyle = theme.muted;
      ctx.font = "11px Inter";
      for (const g of [2, 4, 6]) {
        ctx.beginPath();
        ctx.arc(0, 0, g * unit, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillText(`${g} g`, g * unit * 0.72 + 3, g * unit * 0.72);
      }
      data.traces.forEach((trace, i) => {
        ctx.fillStyle = styles[i].colour;
        ctx.globalAlpha = 0.55;
        for (let n = 0; n < trace.s.length; n++) {
          ctx.beginPath();
          ctx.arc(-trace.lat_g[n] * unit, -trace.long_g[n] * unit, 1.7, 0, Math.PI * 2);
          ctx.fill();
        }
      });
    };
    draw();
    const resize = new ResizeObserver(draw);
    resize.observe(parent);
    return () => resize.disconnect();
  }, [data, styles]);
  return (
    <canvas
      ref={canvas}
      className="h-full w-full"
      role="img"
      aria-label="Cornering against braking and acceleration g-force"
    />
  );
}
