"use client";

import type { ToolboxComponentOption } from "echarts/components";
import type { ECharts, EChartsCoreOption } from "echarts/core";
import { useEffect, useRef, useState } from "react";
import { chartTheme } from "./chartTheme";

type Engine = typeof import("./echartsEngine");
let engineLoad: Promise<Engine> | undefined;
/** The engine is a third of a page's code, so it arrives with the first chart and is then shared. */
const loadEngine = () => (engineLoad ??= import("./echartsEngine"));

export { chartTheme };

type ChartTheme = ReturnType<typeof chartTheme>;

/** One tooltip treatment: dark card, hairline border, soft shadow. */
export function chartTooltip(t: ChartTheme) {
  return {
    backgroundColor: t.popover,
    borderColor: t.lineStrong,
    borderWidth: 1,
    padding: [8, 10],
    textStyle: { color: t.text, fontSize: 12, fontFamily: t.mono },
    extraCssText: "border-radius:8px;box-shadow:0 10px 30px -12px rgba(0,0,0,0.7);",
  };
}

/** Leave the data, remove the chart junk: no axis spine, no ticks, hairline grid. */
export function chartAxis(t: ChartTheme) {
  return {
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: t.muted, fontSize: 12, fontFamily: t.mono },
    nameTextStyle: { color: t.muted, fontSize: 12, fontFamily: t.mono },
    splitLine: { lineStyle: { color: t.line } },
  };
}

const linkedCharts = new Map<string, number>();

type ChartOption = EChartsCoreOption & { toolbox?: ToolboxComponentOption };

/** Every chart can be saved as an image. The tool stays out of sight until the chart is hovered. */
export function withPngExport(option: ChartOption, show = false): ChartOption {
  const toolbox = option.toolbox;
  return {
    ...option,
    toolbox: {
      right: 0,
      top: 0,
      itemSize: 14,
      iconStyle: { borderColor: "#a3a3a3", borderWidth: 1.2 },
      emphasis: { iconStyle: { borderColor: "#f5f5f5" } },
      ...toolbox,
      show,
      feature: {
        ...toolbox?.feature,
        saveAsImage: {
          type: "png",
          pixelRatio: 2,
          title: "Save image",
          backgroundColor: "#191919",
          ...toolbox?.feature?.saveAsImage,
        },
      },
    },
  };
}

/**
 * Owns one ECharts instance bound to a div. `build` receives the element height so layouts
 * that need pixel geometry stay correct; it re-runs on resize and when `deps` change.
 */
export function useECharts(
  build: (el: HTMLDivElement) => ChartOption,
  deps: ReadonlyArray<unknown>,
  events?: Record<string, (params: unknown) => void>,
  cursorGroup?: string,
) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<ECharts | null>(null);
  const builder = useRef(build);
  const handlers = useRef(events);
  const hovered = useRef(false);

  // Declared first so the refs are current before the effects below read them.
  useEffect(() => {
    builder.current = build;
    handlers.current = events;
  });

  const [engine, setEngine] = useState<Engine | null>(null);
  useEffect(() => {
    let live = true;
    void loadEngine().then((loaded) => live && setEngine(loaded));
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    const el = host.current;
    if (!el || !engine) return undefined;
    const instance = engine.init(el, undefined, { renderer: "canvas" });
    chart.current = instance;
    const names = Object.keys(handlers.current ?? {});
    const bound = names.map((name) => {
      const listener = (params: unknown) => handlers.current?.[name]?.(params);
      instance.on(name, listener);
      return [name, listener] as const;
    });
    const ro = new ResizeObserver(() => {
      instance.resize();
      instance.setOption(withPngExport(builder.current(el), hovered.current), { notMerge: true });
    });
    ro.observe(el);
    const showTools = (show: boolean) => () => {
      hovered.current = show;
      instance.setOption({ toolbox: { show } });
    };
    const enter = showTools(true);
    const leave = showTools(false);
    el.addEventListener("pointerenter", enter);
    el.addEventListener("pointerleave", leave);
    return () => {
      ro.disconnect();
      el.removeEventListener("pointerenter", enter);
      el.removeEventListener("pointerleave", leave);
      for (const [name, listener] of bound) instance.off(name, listener);
      instance.dispose();
      chart.current = null;
    };
  }, [engine]);

  useEffect(() => {
    const instance = chart.current;
    if (!engine || !instance || !cursorGroup) return;
    instance.group = cursorGroup;
    linkedCharts.set(cursorGroup, (linkedCharts.get(cursorGroup) ?? 0) + 1);
    engine.connect(cursorGroup);
    return () => {
      const remaining = (linkedCharts.get(cursorGroup) ?? 1) - 1;
      if (remaining) linkedCharts.set(cursorGroup, remaining);
      else {
        linkedCharts.delete(cursorGroup);
        engine.disconnect(cursorGroup);
      }
    };
  }, [engine, cursorGroup]);

  useEffect(() => {
    const el = host.current;
    if (chart.current && el)
      chart.current.setOption(withPngExport(builder.current(el), hovered.current), {
        notMerge: true,
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [engine, ...deps]);

  return host;
}
