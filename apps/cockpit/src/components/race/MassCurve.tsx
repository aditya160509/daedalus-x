"use client";

import { useQuery } from "@tanstack/react-query";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { type RaceSimulationRequest, simulateRace } from "@/lib/api/race";
import { Stat, StatRow } from "@/components/ui/stat";
import { Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";

/** The legal minimum car mass in grams. Heavier cars are legal but slower. */
const RULE_MASS_G = 50.0;
const STEP_G = 2;
const SPAN_G = 30;

/**
 * Race time against car mass from the 50.0 g rule upward, using the same race model as the
 * Race workspace. Every other input (thrust, CdA, Crr, track) is held at the current request.
 */
export function MassCurve({ race }: { race: RaceSimulationRequest }) {
  const masses = Array.from(
    { length: Math.round(SPAN_G / STEP_G) + 1 },
    (_, i) => +(RULE_MASS_G + i * STEP_G).toFixed(2),
  );
  const query = useQuery({
    queryKey: ["mass-curve", race, masses],
    queryFn: () =>
      Promise.all(
        masses.map(async (g) => {
          const sim = await simulateRace({ ...race, mass_kg: g / 1000 });
          return { g, time: sim.finished ? sim.time_s : null };
        }),
      ),
    staleTime: 30_000,
  });
  const points = query.data ?? [];
  const best = points.reduce<{ g: number; time: number } | null>((acc, p) => {
    if (p.time == null) return acc;
    return acc == null || p.time < acc.time ? { g: p.g, time: p.time } : acc;
  }, null);

  const last = points.findLast((p) => p.time != null);
  const perGram =
    best && last?.time != null && last.g > best.g
      ? ((last.time - best.time) / (last.g - best.g)) * 1000
      : null;

  const host = useECharts(() => {
    const t = chartTheme();
    return {
      animation: false,
      textStyle: { fontFamily: t.mono },
      grid: { left: 52, right: 16, top: 24, bottom: 40 },
      toolbox: {
        feature: { saveAsImage: { type: "png", name: "race-time-by-mass" } },
      },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        formatter: (p: Array<{ data: [number, number | null] }>) => {
          const [g, time] = p[0].data;
          return `${g.toFixed(1)} g<br/>${time == null ? "did not finish" : `${time.toFixed(3)} s`}`;
        },
      },
      xAxis: {
        type: "value",
        name: "Car mass, g",
        nameLocation: "middle",
        nameGap: 24,
        min: RULE_MASS_G,
        max: RULE_MASS_G + SPAN_G,
        ...chartAxis(t),
        splitLine: { show: false },
      },
      yAxis: {
        type: "value",
        name: "Race time, s",
        scale: true,
        ...chartAxis(t),
      },
      series: [
        {
          type: "line",
          data: points.map((p) => [p.g, p.time]),
          connectNulls: false,
          symbol: "none",
          lineStyle: { color: t.brand, width: 1.5 },
          markLine: {
            silent: true,
            symbol: "none",
            label: { color: t.text2, fontSize: 12, formatter: "{b}" },
            lineStyle: { color: t.text2, type: "dashed", width: 1 },
            data: [{ name: "50 g rule", xAxis: RULE_MASS_G }],
          },
        },
      ],
    };
  }, [points]);

  return (
    <Panel
      title="What does extra weight cost?"
      description="Race time from the 50 g rule minimum upwards, with everything else held at the current inputs."
      actions={<ProvenanceBadge value="predicted" />}
      bodyClassName="space-y-5 p-4 pt-3"
    >
      {query.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {query.error.message}
        </p>
      ) : query.isPending ? (
        <Skeleton className="h-80" />
      ) : (
        <>
          <StatRow>
            {perGram != null && (
              <Stat size="lg" label="Each extra gram" value={perGram.toFixed(0)} unit="ms" />
            )}
            <Stat
              size="lg"
              label="Best legal mass"
              value={best ? best.g.toFixed(0) : "—"}
              unit={best ? "g" : undefined}
              hint={best ? `${best.time.toFixed(3)} s` : "No car in this range finishes"}
            />
          </StatRow>
          <div
            ref={host}
            className="h-72 w-full"
            role="img"
            aria-label="Race time against car mass from 50 to 80 grams"
          />
        </>
      )}
    </Panel>
  );
}
