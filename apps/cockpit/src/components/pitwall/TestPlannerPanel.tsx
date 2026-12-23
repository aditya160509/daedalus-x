"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Notes } from "@/components/ui/fold";
import { Stat } from "@/components/ui/stat";
import { type NominalInputs, useNominalRace } from "@/lib/nominal";
import {
  TestProtocolPicker,
  TEST_PROTOCOLS,
  type TestProtocolId,
} from "@/components/forms/TestProtocolPicker";
import { AdvancedFields } from "@/components/ui/advanced-fields";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NumberField, Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import { Table } from "@/components/ui/table";
import { getTestPlan } from "@/lib/api/analysis";
import { estimateThrust, parseThrustCsv, type ThrustTrace } from "@/lib/thrust";

const PARAMETERS = {
  cda: "Drag area",
  crr: "Rolling",
  thrust: "Thrust",
} as const;
type Parameter = keyof typeof PARAMETERS;

/** Waits for the shared default inputs, so the plan starts from the same car as the Race page. */
export function TestPlannerPanel() {
  const nominal = useNominalRace();
  if (nominal.data) return <Planner nominal={nominal.data} />;
  return (
    <Panel title="Which test should we run next?" bodyClassName="p-4 pt-3">
      {nominal.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {nominal.error.message}
        </p>
      ) : (
        <Skeleton className="h-96" />
      )}
    </Panel>
  );
}

const MAIN_FIELDS = ["mass", "track", "noise", "budget"];
const COAST_FIELDS = ["fastSpeed", "fastDistance", "slowSpeed", "slowDistance"];

function Planner({ nominal }: { nominal: NominalInputs }) {
  const car = nominal.car;
  const nominalThrust =
    nominal.thrust.kind === "estimate"
      ? estimateThrust(nominal.thrust.params)
      : nominal.thrust.trace;
  const [protocol, setProtocol] = useState<TestProtocolId>("custom");
  const [values, setValues] = useState({
    cda: car.cdaCm2,
    crr: car.crr,
    thrustScale: 1,
    rho: car.rho,
    mass: car.massG,
    ballast: 5,
    track: car.trackM,
    shortTrack: 10,
    noise: 5,
    prior: 20,
    budget: 3,
    fastSpeed: 10,
    fastDistance: 8,
    slowSpeed: 2,
    slowDistance: 1,
  });
  const [pointsSlope, setPointsSlope] = useState(0);
  const [curve, setCurve] = useState<ThrustTrace | null>(null);
  const [curveName, setCurveName] = useState("");
  const [fileError, setFileError] = useState("");
  const [includeCoast, setIncludeCoast] = useState(true);
  const plan = useMutation({ mutationFn: getTestPlan });
  const change = (key: keyof typeof values, value: number) => {
    setValues((v) => ({ ...v, [key]: value }));
    setProtocol("custom");
    plan.reset();
  };
  const fields: {
    key: keyof typeof values;
    label: string;
    unit: string;
    min: number;
    max: number;
    step: number;
  }[] = [
    { key: "cda", label: "Drag area", unit: "cm²", min: 0.001, max: 500, step: 0.1 },
    { key: "crr", label: "Rolling resistance", unit: "", min: 0.0001, max: 1, step: 0.001 },
    { key: "thrustScale", label: "Thrust scale", unit: "×", min: 0.01, max: 5, step: 0.01 },
    { key: "rho", label: "Air density", unit: "kg/m³", min: 0.501, max: 1.499, step: 0.01 },
    { key: "mass", label: "Car mass", unit: "g", min: 1, max: 995, step: 1 },
    { key: "ballast", label: "Added weight", unit: "g", min: 0, max: 999, step: 1 },
    { key: "track", label: "Track length", unit: "m", min: 0.1, max: 100, step: 1 },
    { key: "shortTrack", label: "Second length", unit: "m", min: 0.1, max: 100, step: 1 },
    { key: "noise", label: "Timing error, 1σ", unit: "ms", min: 0.01, max: 1000, step: 0.1 },
    { key: "prior", label: "Doubt before testing", unit: "%", min: 0.1, max: 500, step: 1 },
    { key: "budget", label: "Tests we can run", unit: "tests", min: 1, max: 20, step: 1 },
    ...(includeCoast
      ? [
          {
            key: "fastSpeed" as const,
            label: "Fast push speed",
            unit: "m/s",
            min: 0.1,
            max: 40,
            step: 0.1,
          },
          {
            key: "fastDistance" as const,
            label: "Fast push distance",
            unit: "m",
            min: 0.1,
            max: 100,
            step: 0.1,
          },
          {
            key: "slowSpeed" as const,
            label: "Slow push speed",
            unit: "m/s",
            min: 0.1,
            max: 40,
            step: 0.1,
          },
          {
            key: "slowDistance" as const,
            label: "Slow push distance",
            unit: "m",
            min: 0.1,
            max: 100,
            step: 0.1,
          },
        ]
      : []),
  ];
  const valid =
    fields.every(
      (f) => Number.isFinite(values[f.key]) && values[f.key] >= f.min && values[f.key] <= f.max,
    ) &&
    values.mass + values.ballast <= 1000 &&
    Number.isInteger(values.budget) &&
    !fileError;
  function submit() {
    const masses = [values.mass, values.mass + values.ballast];
    plan.mutate({
      thrust: curve ?? nominalThrust,
      cda_m2: values.cda / 10000,
      crr: values.crr,
      thrust_scale: values.thrustScale,
      rho_kg_m3: values.rho,
      sigma_s: values.noise / 1000,
      prior_relative_sd: values.prior / 100,
      budget: values.budget,
      points_target:
        pointsSlope > 0 ? { track_m: values.track, mass_kg: values.mass / 1000 } : undefined,
      points_per_ms: pointsSlope,
      candidates: [values.track, values.shortTrack].flatMap((track_m) =>
        masses.map((mass) => ({ track_m, mass_kg: mass / 1000 })),
      ),
      coast_downs: includeCoast
        ? [
            {
              speed_mps: values.fastSpeed,
              distance_m: values.fastDistance,
              mass_kg: values.mass / 1000,
            },
            {
              speed_mps: values.slowSpeed,
              distance_m: values.slowDistance,
              mass_kg: values.mass / 1000,
            },
          ]
        : [],
    });
  }
  const result = plan.data;
  const wrong = (f: (typeof fields)[number]) =>
    !Number.isFinite(values[f.key]) || values[f.key] < f.min || values[f.key] > f.max;
  const slopeValid = Number.isFinite(pointsSlope) && pointsSlope >= 0 && pointsSlope <= 100;
  const heavy = values.mass + values.ballast > 1000;
  const group = (keep: (key: string) => boolean) =>
    fields
      .filter((f) => keep(f.key))
      .map((f) => (
        <NumberField
          key={f.key}
          id={`planner-${f.key}`}
          label={f.label}
          unit={f.unit}
          min={f.min}
          max={f.max}
          step={f.step}
          value={values[f.key]}
          onChange={(v) => change(f.key, v)}
        />
      ));
  const isMain = (key: string) => MAIN_FIELDS.includes(key);
  const isCoast = (key: string) => COAST_FIELDS.includes(key);
  return (
    <Panel
      title="Which test should we run next?"
      description="Ranks timed runs at two masses and two lengths, plus push tests with no cartridge, by how much each should teach us. The gains are predicted, not measured."
      actions={<ProvenanceBadge value="predicted" />}
      bodyClassName="grid gap-x-10 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(260px,300px)_minmax(0,1fr)]"
    >
      <fieldset disabled={plan.isPending} className="min-w-0 space-y-5">
        <TestProtocolPicker
          value={protocol}
          onChange={(id) => {
            setProtocol(id);
            if (id !== "custom") {
              const preset = TEST_PROTOCOLS[id];
              setValues((v) => ({
                ...v,
                track: preset.trackM,
                shortTrack: preset.alternativeTrackM,
                noise: preset.timingSdMs,
                budget: preset.budget,
              }));
              setIncludeCoast(preset.coastDown);
            }
            plan.reset();
          }}
        />
        <div className="space-y-3">{group(isMain)}</div>
        <AdvancedFields
          disabled={plan.isPending}
          invalidCount={
            fields.filter((f) => !isMain(f.key) && wrong(f)).length +
            (fileError ? 1 : 0) +
            (heavy ? 1 : 0) +
            (slopeValid ? 0 : 1)
          }
        >
          <div className="space-y-3">
            {group((key) => !isMain(key) && !isCoast(key))}
            <NumberField
              id="test-plan-points-slope"
              label="Points lost per ms"
              unit="pts"
              value={pointsSlope}
              min={0}
              max={100}
              step={0.01}
              onChange={(value) => {
                setPointsSlope(value);
                plan.reset();
              }}
            />
          </div>
          <p className="text-xs text-text-3">
            Set points per ms to rank tests by points instead of by knowledge.
          </p>
          {heavy && (
            <p role="alert" className="text-xs text-destructive">
              Mass plus added weight must stay under 1000 g.
            </p>
          )}
          <label className="flex items-center gap-2 text-xs text-text-2">
            <input
              type="checkbox"
              checked={includeCoast}
              onChange={(e) => {
                setIncludeCoast(e.target.checked);
                setProtocol("custom");
                plan.reset();
              }}
            />
            Include push tests with no cartridge
          </label>
          {includeCoast && <div className="space-y-3">{group(isCoast)}</div>}
          <label htmlFor="planner-thrust" className="grid gap-1.5 text-xs text-text-2">
            Thrust curve file, time in s and force in N
            <Input
              id="planner-thrust"
              type="file"
              accept=".csv,text/csv"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                plan.reset();
                setCurve(null);
                setCurveName("");
                setFileError("");
                if (!file) return;
                try {
                  setCurve(parseThrustCsv(await file.text()));
                  setCurveName(file.name);
                } catch (error) {
                  setFileError(error instanceof Error ? error.message : "Could not read file");
                }
              }}
            />
            <span className="text-text-3">
              {curve ? `Using ${curveName}` : "Without a file, the assumed race curve is used"}
            </span>
          </label>
          {fileError && (
            <p role="alert" className="text-xs text-destructive">
              {fileError}
            </p>
          )}
        </AdvancedFields>
        <Button disabled={!valid || !slopeValid || plan.isPending} onClick={submit}>
          {plan.isPending ? "Working…" : "Rank the tests"}
        </Button>
      </fieldset>
      <div className="min-w-0 space-y-7">
        {plan.isPending ? (
          <Skeleton className="h-64 w-full" />
        ) : plan.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {plan.error.message}
          </p>
        ) : !result?.steps.length ? (
          <div className="space-y-1.5">
            <p className="text-[0.9375rem]">No ranking yet.</p>
            <p className="text-xs text-muted-foreground">
              Pick a day type, check the four numbers, then rank the tests.
            </p>
          </div>
        ) : (
          <>
            <Stat
              label="Run this first"
              value={result.steps[0].kind === "timing_run" ? "Timed run" : "Push test"}
              hint={describe(result.steps[0])}
            />
            <Table aria-label="Tests in order" className="text-left">
              <thead className="text-muted-foreground">
                <tr>
                  <th scope="col" className="py-1.5 font-normal">
                    In order
                  </th>
                  {PARAMETER_KEYS.map((k) => (
                    <th key={k} scope="col" className="py-1.5 pl-4 text-right font-normal">
                      {PARAMETERS[k]}
                    </th>
                  ))}
                  {result.starting_points_sd != null && (
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Points
                    </th>
                  )}
                </tr>
              </thead>
              <tbody>
                <tr className="border-t border-border text-muted-foreground">
                  <td className="py-2.5">Before any test</td>
                  {PARAMETER_KEYS.map((k) => (
                    <td key={k} className="py-2.5 pl-4 text-right">
                      ± {(result.starting_relative_sd[k] * 100).toFixed(0)}%
                    </td>
                  ))}
                  {result.starting_points_sd != null && (
                    <td className="py-2.5 pl-4 text-right">
                      ± {result.starting_points_sd.toFixed(1)}
                    </td>
                  )}
                </tr>
                {result.steps.map((step, i) => (
                  <tr key={`${i}-${step.kind}`} className="border-t border-border">
                    <td className="py-2.5">
                      {i + 1}. {step.kind === "timing_run" ? "Timed run" : "Push test"}
                      <span className="block text-text-3">{describe(step)}</span>
                    </td>
                    {PARAMETER_KEYS.map((k) => (
                      <td key={k} className="py-2.5 pl-4 text-right">
                        ± {(step.relative_sd[k] * 100).toFixed(0)}%
                      </td>
                    ))}
                    {result.starting_points_sd != null && (
                      <td className="py-2.5 pl-4 text-right">
                        {step.points_sd == null ? "—" : `± ${step.points_sd.toFixed(1)}`}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </Table>
            <p className="text-sm">
              {result.poorly_identified.length
                ? `These tests still leave ${result.poorly_identified.map((k) => (PARAMETERS[k as Parameter] ?? k).toLowerCase()).join(" and ")} poorly known.`
                : "After these tests every number is known at least twice as well."}
            </p>
            <Notes
              items={[
                ...result.assumptions,
                "Air density is the same in every test, and every test has the same timing noise.",
                "A push test's starting speed is taken as exact, on a level track with no thrust.",
                "Runs you have already done are not counted.",
              ]}
            />
          </>
        )}
      </div>
    </Panel>
  );
}

const PARAMETER_KEYS = Object.keys(PARAMETERS) as Parameter[];

type Step = Awaited<ReturnType<typeof getTestPlan>>["steps"][number];
const describe = (step: Step) =>
  step.kind === "timing_run"
    ? `${step.track_m} m track, car at ${(step.mass_kg * 1000).toFixed(0)} g`
    : `Start at ${step.speed_mps} m/s, time ${step.distance_m} m, car at ${(step.mass_kg * 1000).toFixed(0)} g`;
