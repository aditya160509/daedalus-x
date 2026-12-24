"use client";

import { FileArrowUp, Pulse } from "@phosphor-icons/react";
import { useMutation } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { chartAxis, chartTheme, chartTooltip, useECharts } from "@/components/charts/useECharts";
import { Button } from "@/components/ui/button";
import { Notes } from "@/components/ui/fold";
import { EmptyState, NumberField, Panel, ProvenanceBadge } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { separateRun, simulateRun, type BlackBoxResult, type Interval } from "@/lib/api/blackBox";

function ForcesChart({ data }: { data: BlackBoxResult }) {
  const host = useECharts(() => {
    const t = chartTheme();
    const { series, thrust_curve: curve } = data;
    const line = (name: string, values: number[], color: string) => ({
      type: "line",
      name,
      showSymbol: false,
      lineStyle: { width: 1.5, color },
      itemStyle: { color },
      data: values.map((v, i) => [series.t_s[i] * 1000, v]),
    });
    const band = (name: string, values: number[], opacity: number) => ({
      type: "line",
      name,
      stack: "band",
      showSymbol: false,
      silent: true,
      tooltip: { show: false },
      lineStyle: { opacity: 0 },
      areaStyle: { color: t.brand, opacity },
      data: values.map((v, i) => [curve.t_s[i] * 1000, v]),
    });
    return {
      animation: false,
      grid: { left: 44, right: 12, top: 34, bottom: 40 },
      legend: {
        top: 0,
        left: 0,
        textStyle: { color: t.muted },
        data: ["Thrust", "Drag", "Friction"],
      },
      tooltip: {
        ...chartTooltip(t),
        trigger: "axis",
        valueFormatter: (v: unknown) => `${Number(v).toFixed(2)} N`,
      },
      xAxis: {
        type: "value",
        ...chartAxis(t),
        name: "Time from launch, ms",
        nameLocation: "middle",
        nameGap: 26,
      },
      yAxis: { type: "value", ...chartAxis(t), name: "Force, N" },
      series: [
        band("Low", curve.low95_n, 0),
        band(
          "Range",
          curve.high95_n.map((v, i) => v - curve.low95_n[i]),
          0.2,
        ),
        line("Thrust", series.thrust_n, t.brand),
        line("Drag", series.drag_n, t.risk),
        line("Friction", series.friction_n, t.ok),
      ],
    };
  }, [data]);
  return (
    <div
      ref={host}
      className="h-64 w-full"
      role="img"
      aria-label="Thrust, drag and friction over the run, with the 95 % range of thrust shaded"
    />
  );
}

function Result({ data }: { data: BlackBoxResult }) {
  const range = (i: Interval, digits: number, scale = 1) =>
    `${(i.low95 * scale).toFixed(digits)} to ${(i.high95 * scale).toFixed(digits)}`;
  const truth = (value: number | undefined, digits: number, scale = 1) =>
    value === undefined ? "" : `, true ${(value * scale).toFixed(digits)}`;
  return (
    <div className="min-w-0 space-y-6">
      {data.warnings.map((warning) => (
        <p key={warning} className="text-sm text-risk">
          {warning}
        </p>
      ))}
      <StatRow>
        <Stat
          label="Thrust, total push"
          value={data.thrust_impulse_n_s.value.toFixed(2)}
          unit="N s"
          hint={range(data.thrust_impulse_n_s, 2) + truth(data.truth?.thrust_impulse_n_s, 2)}
        />
        <Stat
          label="Thrust, peak"
          value={data.thrust_peak_n.value.toFixed(1)}
          unit="N"
          tone={data.clipped_s > 0 ? "risk" : "default"}
          hint={range(data.thrust_peak_n, 1) + truth(data.truth?.thrust_peak_n, 1)}
        />
        <Stat
          label="Drag area"
          value={data.drag_useful ? (data.cda_m2.value * 1e4).toFixed(1) : "Not useful"}
          unit={data.drag_useful ? "cm²" : undefined}
          tone={data.drag_useful ? "default" : "risk"}
          hint={range(data.cda_m2, 1, 1e4) + truth(data.truth?.cda_m2, 1, 1e4)}
        />
        <Stat
          label="Friction"
          value={(data.friction_n.value * 1000).toFixed(0)}
          unit="mN"
          hint={range(data.friction_n, 0, 1000) + truth(data.truth?.friction_n, 0, 1000)}
        />
        <Stat
          label={`All resistance at ${data.coast_speed_m_s.toFixed(0)} m/s`}
          value={data.coast_resistance_n.value.toFixed(2)}
          unit="N"
          hint={range(data.coast_resistance_n, 2)}
        />
        <Stat
          label="Vibration"
          value={data.vibration_g.toFixed(2)}
          unit="g"
          hint={
            data.vibration_needed_g === null
              ? undefined
              : `${data.vibration_needed_g.toFixed(2)} g would do`
          }
        />
      </StatRow>
      <p className="text-xs text-text-3">Small print under each number: 95 % range.</p>
      <ForcesChart data={data} />
      <Notes items={data.assumptions} />
    </div>
  );
}

/** One accelerometer run, split into thrust, drag and friction. */
export function BlackBoxPanel() {
  const file = useRef<HTMLInputElement>(null);
  const [mass, setMass] = useState(55);
  const [gas, setGas] = useState(0);
  const [limit, setLimit] = useState(200);
  const [burn, setBurn] = useState(450);
  const [runTime, setRunTime] = useState(0);
  const [vibration, setVibration] = useState(0.5);
  const [seed, setSeed] = useState(0);
  const run = useMutation({
    mutationFn: async (source: File | "simulated") =>
      source === "simulated"
        ? simulateRun({ vibration_g: vibration, sensor_range_g: limit, seed })
        : separateRun(await source.text(), {
            mass_kg: mass / 1000,
            sensor_range_g: limit,
            gas_kg: gas / 1000,
            burn_s: burn / 1000,
            run_time_s: runTime > 0 ? runTime : null,
          }),
  });
  const fields = [
    ["mass", "Car with cartridge", "g", mass, setMass, 1, 1000, 0.1],
    ["gas", "Gas that leaves", "g", gas, setGas, 0, 20, 0.1],
    ["limit", "Sensor limit", "g-force", limit, setLimit, 2, 2000, 1],
    ["burn", "Thrust ends after", "ms", burn, setBurn, 50, 2000, 10],
    ["time", "Timed run, 0 if none", "s", runTime, setRunTime, 0, 10, 0.001],
  ] as const;
  const invalid =
    fields.some(([, , , v, , min, max]) => !(v >= min && v <= max)) ||
    !(vibration >= 0 && vibration <= 20);
  return (
    <Panel
      title="Black box"
      description="Splits one run of an on-car accelerometer into thrust, drag and friction, each with its error."
      actions={run.data && <ProvenanceBadge value={run.data.provenance} />}
      bodyClassName="grid gap-x-10 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(260px,340px)_minmax(0,1fr)]"
    >
      <fieldset disabled={run.isPending} className="min-w-0 space-y-3 disabled:opacity-60">
        {fields.map(([id, label, unit, value, onChange, min, max, step]) => (
          <NumberField
            key={id}
            id={`blackbox-${id}`}
            {...{ label, unit, value, onChange, min, max, step }}
          />
        ))}
        <input
          ref={file}
          type="file"
          accept=".csv,text/csv"
          className="hidden"
          onChange={(event) => {
            const chosen = event.target.files?.[0];
            if (chosen) run.mutate(chosen);
            event.target.value = "";
          }}
        />
        <Button className="w-full" disabled={invalid} onClick={() => file.current?.click()}>
          <FileArrowUp /> Import a run
        </Button>
        <p className="text-xs text-text-3">
          CSV with time_s or time_ms, and accel_g or accel_m_s2, positive forwards. Start recording
          before launch.
        </p>
        <NumberField
          id="blackbox-vibration"
          label="Made-up vibration"
          unit="g-force"
          value={vibration}
          min={0}
          max={20}
          step={0.1}
          onChange={setVibration}
        />
        <Button
          className="w-full"
          variant="secondary"
          disabled={invalid}
          onClick={() => {
            setSeed(seed + 1);
            run.mutate("simulated");
          }}
        >
          <Pulse /> Try a simulated run
        </Button>
      </fieldset>
      {run.data ? (
        <Result data={run.data} />
      ) : (
        <EmptyState
          icon={<Pulse />}
          title={run.error ? "This run could not be split" : "No run yet"}
        >
          {run.error?.message ??
            "Import a recording from the car, or try a simulated run to see what one run can tell."}
        </EmptyState>
      )}
    </Panel>
  );
}
