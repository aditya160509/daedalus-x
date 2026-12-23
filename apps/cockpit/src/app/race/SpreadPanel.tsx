"use client";

import { type MonteCarlo, type UncertaintyInput } from "@/lib/api/race";
import { SpreadChart } from "@/components/charts/SpreadChart";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Notes } from "@/components/ui/fold";
import { NumberField, Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Stat } from "@/components/ui/stat";

const INPUTS: Record<string, string> = {
  cartridge_mass: "Cartridge mass",
  tether_force: "Tether drag",
};

type RelativeKey = "thrust" | "cda" | "mass" | "crr";
const LABELS: Record<RelativeKey, string> = {
  thrust: "Thrust",
  cda: "Drag area",
  mass: "Mass",
  crr: "Rolling",
};

const UNCERTAINTY_KEYS = [
  "thrust",
  "cda",
  "mass",
  "crr",
] as const satisfies ReadonlyArray<RelativeKey>;
const isUncertaintyKey = (k: string): k is RelativeKey =>
  (UNCERTAINTY_KEYS as ReadonlyArray<string>).includes(k);

/**
 * Race-time spread from input uncertainty (Monte Carlo). The query lives in the workspace so
 * the same samples also drive the p5–p95 velocity fan on the telemetry wall.
 */
export function SpreadPanel({
  data,
  error,
  fetching,
  uncertainty,
  onUncertainty,
}: {
  data?: MonteCarlo;
  error: Error | null;
  fetching: boolean;
  uncertainty: UncertaintyInput;
  onUncertainty: (u: UncertaintyInput) => void;
}) {
  const p = data?.percentiles_s ?? {};
  // The sign only says which way an input pushes; here the question is how hard.
  const ranked = Object.entries(data?.sensitivity ?? {})
    .map(([name, rho]): [string, number] => [name, Math.abs(rho)])
    .toSorted((a, b) => b[1] - a[1]);

  return (
    <Panel
      title="How much will race times vary?"
      description={`Races the car ${(data?.n ?? 1000).toLocaleString("en-GB")} times with small random changes to the inputs. These are simulated races, not measured ones.`}
      actions={
        <>
          {fetching && <span className="text-xs text-muted-foreground">Updating…</span>}
          <ProvenanceBadge value="predicted" />
        </>
      }
      bodyClassName="grid gap-x-12 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(0,1fr)_minmax(260px,300px)]"
    >
      <div className="min-w-0 space-y-7">
        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error.message}
          </p>
        ) : !data ? (
          <Skeleton className="h-96" />
        ) : (
          <>
            <Stat
              size="lg"
              label="9 races out of 10 land between"
              value={p.p5 == null ? "No finish" : `${p.p5.toFixed(3)} and ${p.p95.toFixed(3)}`}
              unit={p.p5 == null ? undefined : "s"}
              hint={`${p.p50 == null ? "" : `Typical race ${p.p50.toFixed(3)} s. `}${(data.finish_fraction * 100).toFixed(0)}% of races finish.`}
              tone={data.finish_fraction < 1 ? "risk" : "default"}
            />
            {data.histogram.counts.length > 0 ? (
              <div className="h-60">
                <SpreadChart
                  edges={data.histogram.edges_s}
                  counts={data.histogram.counts}
                  percentiles={data.percentiles_s}
                  caption=""
                />
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                Every car stopped before the line. Lower the friction or raise the thrust.
              </p>
            )}
            <section>
              <h3 className="mb-2 text-xs text-muted-foreground">
                What causes the spread, from 0 (nothing) to 1 (all of it)
              </h3>
              <Tornado ranked={ranked} />
            </section>
          </>
        )}
      </div>
      <div className="min-w-0 space-y-3">
        <p className="text-xs text-muted-foreground">How much each input can change, 1σ</p>
        {UNCERTAINTY_KEYS.map((k) => (
          <NumberField
            key={k}
            id={`mc-${k}`}
            label={LABELS[k]}
            unit="%"
            value={+(uncertainty[k] * 100).toFixed(2)}
            min={0}
            max={49}
            step={0.5}
            onChange={(v) => onUncertainty({ ...uncertainty, [k]: v / 100 })}
          />
        ))}
        <NumberField
          id="mc-cartridge"
          label="Cartridge mass, ±"
          unit="g"
          value={uncertainty.cartridge_mass_half_range_g ?? 0}
          min={0}
          max={5}
          step={0.1}
          onChange={(v) => onUncertainty({ ...uncertainty, cartridge_mass_half_range_g: v })}
        />
        <NumberField
          id="mc-tether"
          label="Tether drag"
          unit="N"
          value={uncertainty.tether_force_scale_n ?? 0}
          min={0}
          max={2}
          step={0.01}
          onChange={(v) => onUncertainty({ ...uncertainty, tether_force_scale_n: v })}
        />
        <NumberField
          id="mc-gas"
          label="Gas leaving the car"
          unit="g"
          value={uncertainty.expelled_gas_g ?? 0}
          min={0}
          max={20}
          step={0.1}
          onChange={(v) => onUncertainty({ ...uncertainty, expelled_gas_g: v })}
        />
        <Notes
          title="What these mean"
          items={[
            "Cartridge mass is equally likely anywhere in its range.",
            "Tether drag only ever slows the car down.",
            "Gas leaves the car in step with thrust. Its mass is part of the starting mass.",
          ]}
        />
      </div>
    </Panel>
  );
}

/** Strength of the rank correlation between each input and race time, strongest first. */
function Tornado({ ranked }: { ranked: Array<[string, number]> }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const rows = [...ranked].reverse();
    return {
      animation: false,
      textStyle: { fontFamily: t.mono },
      grid: { left: 100, right: 40, top: 0, bottom: 0 },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (v: unknown) => (typeof v === "number" ? v.toFixed(2) : "—"),
      },
      xAxis: { type: "value", min: 0, max: 1, show: false },
      yAxis: {
        type: "category",
        data: rows.map(([k]) => (isUncertaintyKey(k) ? LABELS[k] : (INPUTS[k] ?? k))),
        ...chartAxis(t),
        splitLine: { show: false },
        axisLabel: { color: t.text2, fontSize: 12 },
      },
      series: [
        {
          type: "bar",
          barWidth: 8,
          data: rows.map(([, rho]) => ({
            value: rho,
            itemStyle: { color: t.brand, borderRadius: 3 },
          })),
          label: {
            show: true,
            position: "right",
            color: t.muted,
            fontSize: 12,
            formatter: (p: { value: number }) => p.value.toFixed(2),
          },
        },
      ],
    };
  }, [ranked]);
  return (
    <div
      ref={host}
      className="h-36 w-full"
      role="img"
      aria-label="How strongly each input causes the spread"
    />
  );
}
