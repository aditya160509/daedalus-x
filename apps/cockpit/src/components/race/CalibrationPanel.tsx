"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Field, selectClass } from "@/components/ui/field";
import { Fold, Notes } from "@/components/ui/fold";
import { Stat, StatRow } from "@/components/ui/stat";
import { Table } from "@/components/ui/table";
import { type NominalInputs, useNominalRace } from "@/lib/nominal";
import {
  TestProtocolPicker,
  TEST_PROTOCOLS,
  type TestProtocolId,
} from "@/components/forms/TestProtocolPicker";
import { AdvancedFields } from "@/components/ui/advanced-fields";
import { Button } from "@/components/ui/button";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Input } from "@/components/ui/input";
import { NumberField, Panel, ProvenanceBadge, Skeleton } from "@/components/ui/primitives";
import {
  calibrateBayesian,
  getCalibrationStudy,
  listCalibrationStudies,
  previewTimingImport,
  type CalibrationStudyDetail,
  type TimingImport,
} from "@/lib/api/data";
import { comparisonRows, type StudyComparisonRow } from "@/lib/calibrationCompare";
import { calibrationTimingFile, readRaceDayLedger } from "@/lib/raceDayLedger";
import { estimateThrust, parseThrustCsv, type ThrustTrace } from "@/lib/thrust";
import { outlierRowIndices } from "@/lib/timingRows";
import {
  CalibrationDensity,
  HeldOutPlot,
  PredictiveDiagnostics,
  RepeatRunControl,
} from "./CalibrationPlots";

type TimingPreview = TimingImport & {
  /** Saved studies do not store the importer's flags; say so instead of inventing them. */
  outliersKnown: boolean;
};

const LABELS: Record<string, { label: string; unit: string; scale: number; digits: number }> = {
  cda_m2: { label: "Drag area", unit: "cm²", scale: 10000, digits: 1 },
  crr: { label: "Rolling resistance", unit: "", scale: 1, digits: 3 },
  thrust_scale: { label: "Thrust scale", unit: "×", scale: 1, digits: 2 },
  extra_noise_s: { label: "Extra run-to-run noise", unit: "ms", scale: 1000, digits: 1 },
  offset_s: { label: "Constant offset", unit: "ms", scale: 1000, digits: 1 },
};

const MAX_COMPARE = 5;

const COMPARISON_COLUMNS: DataColumn<StudyComparisonRow>[] = [
  {
    accessorKey: "study_id",
    header: "Study",
    cell: (cell) => <span>{new Date(cell.row.original.created_at).toLocaleString("en-GB")}</span>,
  },
  {
    accessorKey: "n_runs",
    header: "Runs, kept back",
    meta: { numeric: true },
    cell: (cell) => `${String(cell.getValue())}, ${cell.row.original.n_held_out}`,
  },
  {
    accessorKey: "effective_sample_size",
    header: "Effective draws",
    meta: { numeric: true },
    cell: (cell) => {
      const value = cell.getValue();
      return typeof value === "number" ? value.toFixed(1) : "—";
    },
  },
  {
    accessorKey: "mae_ms",
    header: "Typical miss, ms",
    meta: { numeric: true },
    cell: (cell) => {
      const value = cell.getValue();
      return typeof value === "number" ? value.toFixed(0) : "not evaluated";
    },
  },
  {
    accessorKey: "rmse_ms",
    header: "RMS miss, ms",
    meta: { numeric: true },
    cell: (cell) => {
      const value = cell.getValue();
      return typeof value === "number" ? value.toFixed(0) : "not evaluated";
    },
  },
  {
    accessorKey: "comparability",
    header: "Can it be compared?",
    cell: (cell) => (
      <span>
        <span className="block">{String(cell.getValue())}</span>
        <span className="block text-xs text-muted-foreground">
          {cell.row.original.source_labels.length
            ? cell.row.original.source_labels.join(", ")
            : "no source label stored"}
        </span>
      </span>
    ),
  },
];

/** Fetch at most five saved studies in pairs; opening the comparison never reruns a fit. */
async function fetchStudyDetails(ids: string[]): Promise<CalibrationStudyDetail[]> {
  const details: CalibrationStudyDetail[] = [];
  for (let index = 0; index < ids.length; index += 2) {
    // oxlint-disable-next-line no-await-in-loop -- batches of two bound concurrent study reads
    details.push(...(await Promise.all(ids.slice(index, index + 2).map(getCalibrationStudy))));
  }
  return details;
}

async function fileToBase64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(binary);
}

function pointsToImport(
  filename: string,
  points: CalibrationStudyDetail["inputs"]["points"],
): TimingPreview {
  return {
    filename,
    units: {},
    warnings: [],
    outlier_indices: [],
    outliersKnown: false,
    rows: points.map((point, index) => ({
      run_no: index + 1,
      lane: "",
      time_s: point.time_s,
      reaction_s: null,
      mass_kg: point.mass_kg,
      notes: "",
    })),
  };
}

/** Waits for the shared default inputs, which are the starting guess of every fit. */
export function CalibrationPanel() {
  const nominal = useNominalRace();
  if (nominal.data) return <Calibration nominal={nominal.data} />;
  return nominal.isError ? (
    <Panel title="What do our timed runs tell us?">
      <p role="alert" className="p-4 text-sm text-destructive">
        {nominal.error.message}
      </p>
    </Panel>
  ) : (
    <Skeleton className="h-96" />
  );
}

const MAIN_FIELDS = ["mass", "track", "sigma"];

function Calibration({ nominal }: { nominal: NominalInputs }) {
  const [ledger, setLedger] = useState<ReturnType<typeof readRaceDayLedger>>([]);
  const [raceDaySession, setRaceDaySession] = useState("");
  const [raceDayLane, setRaceDayLane] = useState<"A" | "B">("A");
  const [raceDayError, setRaceDayError] = useState("");
  const [protocol, setProtocol] = useState<TestProtocolId>("custom");
  const queryClient = useQueryClient();
  const [training, setTraining] = useState<TimingPreview | null>(null);
  const [held, setHeld] = useState<TimingPreview | null>(null);
  const [curve, setCurve] = useState<ThrustTrace | null>(null);
  const [curveName, setCurveName] = useState("");
  const [curveError, setCurveError] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [files, setFiles] = useState<{ training: File | null; held: File | null }>({
    training: null,
    held: null,
  });
  const [openedStudy, setOpenedStudy] = useState<string | null>(null);
  const [values, setValues] = useState({
    mass: nominal.car.massG,
    track: nominal.car.trackM,
    heldTrack: nominal.car.trackM,
    sigma: 5,
    cda: nominal.car.cdaCm2,
    crr: nominal.car.crr,
    scale: 1,
    logSd: 0.3,
    noise: 10,
    offset: 20,
    rho: nominal.car.rho,
  });
  const studies = useQuery({
    queryKey: ["calibration-studies"],
    queryFn: listCalibrationStudies,
  });
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const comparison = useQuery({
    queryKey: ["calibration-comparison", compareIds],
    queryFn: () => fetchStudyDetails(compareIds),
    enabled: compareIds.length > 0,
  });
  const fit = useMutation({
    mutationFn: calibrateBayesian,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["calibration-studies"] });
      void queryClient.invalidateQueries({ queryKey: ["evidence"] });
    },
  });
  const open = useMutation({
    mutationFn: (studyId: string) => getCalibrationStudy(studyId),
    onSuccess: (detail) => {
      const inputs = detail.inputs;
      const points = inputs.points;
      const first = points[0];
      setValues({
        mass: first ? first.mass_kg * 1000 : values.mass,
        track: first ? first.track_m : values.track,
        heldTrack: inputs.held_out[0] ? inputs.held_out[0].track_m : values.heldTrack,
        sigma: first ? first.sigma_s * 1000 : values.sigma,
        cda: inputs.cda_m2 * 10000,
        crr: inputs.crr,
        scale: inputs.thrust_scale,
        logSd: inputs.log_sd,
        noise: inputs.extra_noise_scale_s * 1000,
        offset: inputs.offset_sd_s * 1000,
        rho: inputs.rho_kg_m3,
      });
      setTraining(pointsToImport(detail.study.source_labels[0] ?? "saved calibration", points));
      setHeld(
        inputs.held_out.length
          ? pointsToImport(detail.study.source_labels[1] ?? "saved held-out", inputs.held_out)
          : null,
      );
      setCurve({ t_s: inputs.thrust_t_s, force_n: inputs.thrust_force_n });
      setCurveName("stored thrust curve");
      setCurveError("");
      setConfirmed(false);
      setFiles({ training: null, held: null });
      setOpenedStudy(detail.study.study_id);
      setProtocol("custom");
      fit.reset();
    },
  });
  const upload = useMutation({
    mutationFn: ({ file }: { file: File; target: "training" | "held" }) =>
      previewTimingImport(file),
    onSuccess: (data, variables) => {
      const preview: TimingPreview = { ...data, outliersKnown: true };
      if (variables.target === "training") setTraining(preview);
      else setHeld(preview);
      fit.reset();
      setOpenedStudy(null);
    },
  });
  const fields = [
    {
      key: "mass" as const,
      label: "Mass, if not in file",
      unit: "g",
      min: 1,
      max: 1000,
      step: 1,
    },
    {
      key: "track" as const,
      label: "Track length",
      unit: "m",
      min: 0.1,
      max: 100,
      step: 1,
    },
    ...(held
      ? [
          {
            key: "heldTrack" as const,
            label: "Track, check runs",
            unit: "m",
            min: 0.1,
            max: 100,
            step: 1,
          },
        ]
      : []),
    {
      key: "sigma" as const,
      label: "Timing error, 1σ",
      unit: "ms",
      min: 0.01,
      max: 1000,
      step: 0.1,
    },
    {
      key: "cda" as const,
      label: "Drag area",
      unit: "cm²",
      min: 0.001,
      max: 500,
      step: 0.1,
    },
    {
      key: "crr" as const,
      label: "Rolling resistance",
      unit: "",
      min: 0.0001,
      max: 1,
      step: 0.001,
    },
    {
      key: "scale" as const,
      label: "Thrust scale",
      unit: "×",
      min: 0.01,
      max: 5,
      step: 0.01,
    },
    {
      key: "logSd" as const,
      label: "Doubt in those three",
      unit: "",
      min: 0.01,
      max: 2,
      step: 0.01,
    },
    {
      key: "noise" as const,
      label: "Extra noise",
      unit: "ms",
      min: 0.01,
      max: 1000,
      step: 1,
    },
    { key: "offset" as const, label: "Offset, 1σ", unit: "ms", min: 0.01, max: 1000, step: 1 },
    {
      key: "rho" as const,
      label: "Air density",
      unit: "kg/m³",
      min: 0.501,
      max: 1.499,
      step: 0.01,
    },
  ];
  const valid =
    fields.every(
      (f) => Number.isFinite(values[f.key]) && values[f.key] >= f.min && values[f.key] <= f.max,
    ) &&
    !!training &&
    training.rows.length <= 30 &&
    (!held || held.rows.length <= 20) &&
    confirmed &&
    !curveError &&
    !upload.isPending;
  const runRows = (data: TimingImport, track_m: number) =>
    data.rows.map((r) => ({
      time_s: r.time_s,
      track_m,
      sigma_s: values.sigma / 1000,
      mass_kg: r.mass_kg ?? values.mass / 1000,
    }));
  const result = fit.data;
  const scored = result?.held_out ?? [];
  const errorScore = scored.length
    ? {
        biasMs: (1000 * scored.reduce((sum, row) => sum + row.error_s, 0)) / scored.length,
        maeMs: (1000 * scored.reduce((sum, row) => sum + Math.abs(row.error_s), 0)) / scored.length,
        rmseMs:
          1000 * Math.sqrt(scored.reduce((sum, row) => sum + row.error_s ** 2, 0) / scored.length),
        covered: scored.filter((row) => row.measured_s >= row.p05_s && row.measured_s <= row.p95_s)
          .length,
      }
    : null;
  const previews = [training, held].filter((x): x is TimingPreview => !!x);
  const wrong = (f: (typeof fields)[number]) =>
    !Number.isFinite(values[f.key]) || values[f.key] < f.min || values[f.key] > f.max;
  const group = (main: boolean) =>
    fields
      .filter((f) => MAIN_FIELDS.includes(f.key) === main)
      .map((f) => (
        <NumberField
          key={f.key}
          id={`cal-${f.key}`}
          label={f.label}
          unit={f.unit}
          min={f.min}
          max={f.max}
          step={f.step}
          value={values[f.key]}
          onChange={(value) => {
            setValues((v) => ({ ...v, [f.key]: value }));
            setProtocol("custom");
            fit.reset();
          }}
        />
      ));
  const drag = result?.summaries.cda_m2;
  const tooMany =
    (training && training.rows.length > 30 && "Use at most 30 runs at a time.") ||
    (held && held.rows.length > 20 && "Use at most 20 check runs at a time.");
  return (
    <div className="space-y-3">
      <Panel
        title="What do our timed runs tell us?"
        description="Finds the drag, friction and thrust that best explain your measured times, and how sure that is. Files, settings and results are saved as evidence."
        actions={<ProvenanceBadge value="estimated" />}
        bodyClassName="grid gap-x-10 gap-y-8 p-4 pt-3 lg:grid-cols-[minmax(260px,300px)_minmax(0,1fr)]"
      >
        <fieldset disabled={fit.isPending || upload.isPending} className="min-w-0 space-y-5">
          {(["training", "held"] as const).map((target) => (
            <label
              key={target}
              htmlFor={`cal-${target}`}
              className="grid gap-1.5 text-xs text-text-2"
            >
              {target === "training" ? "Timed runs" : "Runs kept back to check it, optional"}
              <Input
                id={`cal-${target}`}
                type="file"
                accept=".csv,.xlsx"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (target === "training") setTraining(null);
                  else setHeld(null);
                  setFiles((f) => ({ ...f, [target]: file ?? null }));
                  setOpenedStudy(null);
                  fit.reset();
                  upload.reset();
                  if (file) upload.mutate({ file, target });
                }}
              />
              {target === "training" && !training && (
                <span className="text-text-3">
                  CSV or Excel with columns time [s] and, if you have it, mass [g]
                </span>
              )}
            </label>
          ))}
          {upload.isPending && <p className="text-xs text-muted-foreground">Reading the file…</p>}
          {upload.isError && (
            <p role="alert" className="text-xs text-destructive">
              {upload.error.message}
            </p>
          )}
          <Fold title="Or take runs from Race day">
            <div className="space-y-3 text-xs">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  const saved = readRaceDayLedger();
                  setLedger(saved);
                  setRaceDaySession(saved.at(-1)?.session ?? "");
                  setRaceDayError(saved.length ? "" : "No Race day runs in this browser yet.");
                }}
              >
                Find Race day sessions
              </Button>
              {ledger.length > 0 && (
                <div className="grid gap-2">
                  <Field label="Session">
                    <select
                      value={raceDaySession}
                      onChange={(e) => setRaceDaySession(e.target.value)}
                      className={selectClass}
                    >
                      {[...new Set(ledger.map((r) => r.session))].map((session) => (
                        <option key={session}>{session}</option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Lane">
                    <select
                      value={raceDayLane}
                      onChange={(e) => setRaceDayLane(e.target.value === "B" ? "B" : "A")}
                      className={selectClass}
                    >
                      <option>A</option>
                      <option>B</option>
                    </select>
                  </Field>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      try {
                        const file = calibrationTimingFile(ledger, raceDaySession, raceDayLane);
                        setFiles((old) => ({ ...old, training: file }));
                        setTraining(null);
                        setConfirmed(false);
                        setRaceDayError("");
                        upload.mutate({ file, target: "training" });
                      } catch (error) {
                        setRaceDayError(error instanceof Error ? error.message : String(error));
                      }
                    }}
                  >
                    Use these runs
                  </Button>
                </div>
              )}
              {raceDayError && (
                <p role="alert" className="text-destructive">
                  {raceDayError}
                </p>
              )}
            </div>
          </Fold>
          <TestProtocolPicker
            value={protocol}
            onChange={(id) => {
              setProtocol(id);
              if (id !== "custom") {
                const preset = TEST_PROTOCOLS[id];
                setValues((v) => ({
                  ...v,
                  track: preset.trackM,
                  heldTrack: preset.trackM,
                  sigma: preset.timingSdMs,
                }));
              }
              setConfirmed(false);
              setOpenedStudy(null);
              fit.reset();
            }}
          />
          <div className="space-y-3">{group(true)}</div>
          <AdvancedFields
            title="Starting guesses"
            disabled={fit.isPending || upload.isPending}
            invalidCount={
              fields.filter((f) => !MAIN_FIELDS.includes(f.key) && wrong(f)).length +
              (curveError ? 1 : 0)
            }
          >
            <div className="space-y-3">{group(false)}</div>
            <label htmlFor="cal-thrust" className="grid gap-1.5 text-xs text-text-2">
              Thrust curve file, time in s and force in N
              <Input
                id="cal-thrust"
                type="file"
                accept=".csv,text/csv"
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  setCurve(null);
                  setCurveName("");
                  setCurveError("");
                  fit.reset();
                  if (!file) return;
                  try {
                    setCurve(parseThrustCsv(await file.text()));
                    setCurveName(file.name);
                  } catch (error) {
                    setCurveError(error instanceof Error ? error.message : "Could not read file");
                  }
                }}
              />
              <span className="text-text-3">
                {curve ? `Using ${curveName}` : "Without a file, the assumed race curve is used"}
              </span>
            </label>
            {curveError && (
              <p role="alert" className="text-xs text-destructive">
                {curveError}
              </p>
            )}
          </AdvancedFields>
          <label className="flex items-start gap-2 text-xs text-text-2">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={confirmed}
              onChange={(e) => {
                setConfirmed(e.target.checked);
                fit.reset();
              }}
            />
            These are car times without the driver's reaction, and no run is in both files.
          </label>
          <Button
            disabled={!valid || fit.isPending}
            onClick={async () => {
              if (!training) return;
              const thrust =
                curve ??
                (nominal.thrust.kind === "estimate"
                  ? estimateThrust(nominal.thrust.params)
                  : nominal.thrust.trace);
              const chosen = [
                { file: files.training, role: "training" as const },
                { file: files.held, role: "held_out" as const },
              ].filter(
                (item): item is { file: File; role: "training" | "held_out" } => !!item.file,
              );
              const source_files = await Promise.all(
                chosen.map(async ({ file, role }) => ({
                  label: file.name,
                  role,
                  content_b64: await fileToBase64(file),
                })),
              );
              fit.mutate({
                points: runRows(training, values.track),
                held_out: held ? runRows(held, values.heldTrack) : [],
                thrust_t_s: thrust.t_s,
                thrust_force_n: thrust.force_n,
                cda_m2: values.cda / 10000,
                crr: values.crr,
                thrust_scale: values.scale,
                log_sd: values.logSd,
                extra_noise_scale_s: values.noise / 1000,
                offset_sd_s: values.offset / 1000,
                rho_kg_m3: values.rho,
                seed: 0,
                source_files,
              });
            }}
          >
            {fit.isPending ? "Working…" : "Calibrate"}
          </Button>
        </fieldset>
        <div className="min-w-0 space-y-7">
          {tooMany && (
            <p role="alert" className="text-sm text-destructive">
              {tooMany}
            </p>
          )}
          {fit.isPending ? (
            <Skeleton className="h-64" />
          ) : fit.isError ? (
            <p role="alert" className="text-sm text-destructive">
              {fit.error.message}
            </p>
          ) : !result ? (
            <div className="space-y-1.5">
              <p className="text-[0.9375rem]">
                {training
                  ? `${training.rows.length} runs loaded. Tick the box, then calibrate.`
                  : "Add your timed runs to begin."}
              </p>
              <p className="text-xs text-muted-foreground">
                {openedStudy
                  ? "Loaded from a saved result. Calibrating again saves a new one."
                  : "Times alone cannot always tell drag from friction. The result says how sure each one is."}
              </p>
            </div>
          ) : (
            <>
              {drag && (
                <Stat
                  size="lg"
                  label="Drag area that fits best"
                  value={(drag.median * 1e4).toFixed(1)}
                  unit="cm²"
                  hint={`9 in 10 chance it is between ${(drag.p05 * 1e4).toFixed(1)} and ${(drag.p95 * 1e4).toFixed(1)}`}
                />
              )}
              {result.warnings.map((w) => (
                <p key={w} className="text-xs text-risk">
                  {w}
                </p>
              ))}
              <Table aria-label="Fitted values" className="text-left">
                <thead className="text-muted-foreground">
                  <tr>
                    <th scope="col" className="py-1.5 font-normal">
                      Value
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Best
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      9 in 10 range
                    </th>
                    <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                      Doubt removed
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(result.summaries).map(([key, s]) => {
                    const label = LABELS[key];
                    if (!label) return null;
                    const show = (v: number) => (v * label.scale).toFixed(label.digits);
                    return (
                      <tr key={key} className="border-t border-border">
                        <th scope="row" className="py-2.5 font-normal">
                          {label.label}
                        </th>
                        <td className="py-2.5 pl-4 text-right">
                          {show(s.median)} {label.unit}
                        </td>
                        <td className="py-2.5 pl-4 text-right text-muted-foreground">
                          {show(s.p05)} to {show(s.p95)}
                        </td>
                        <td className="py-2.5 pl-4 text-right text-muted-foreground">
                          {s.information_gain == null
                            ? "—"
                            : `${(s.information_gain * 100).toFixed(0)}%`}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </Table>
              {errorScore ? (
                <section className="space-y-5" aria-label="Check against runs kept back">
                  <StatRow>
                    <Stat
                      label="Check runs inside the range"
                      value={`${errorScore.covered} of ${scored.length}`}
                      tone={errorScore.covered / scored.length < 0.7 ? "risk" : "ok"}
                    />
                    <Stat label="Typical miss" value={errorScore.maeMs.toFixed(0)} unit="ms" />
                    <Stat
                      label="Leans"
                      value={Math.abs(errorScore.biasMs).toFixed(0)}
                      unit={errorScore.biasMs > 0 ? "ms slow" : "ms fast"}
                    />
                  </StatRow>
                  <HeldOutPlot
                    rows={result.held_out}
                    labels={result.held_out.map((_, index) => `Run ${index + 1}`)}
                  />
                  <Fold title="Closer look at the check">
                    <PredictiveDiagnostics rows={result.held_out} />
                  </Fold>
                </section>
              ) : (
                <p className="text-sm text-risk">
                  Not checked yet. Add runs that were kept back to test this result.
                </p>
              )}
              <Fold title="Before and after the runs">
                <div className="grid gap-6 xl:grid-cols-2">
                  {Object.entries(result.density_curves).map(([key, bins]) => {
                    const variable = LABELS[key];
                    return variable && <CalibrationDensity key={key} {...variable} bins={bins} />;
                  })}
                </div>
              </Fold>
              <Notes
                title="How this was worked out"
                items={[
                  `Bayesian fit with 300 draws, seed ${result.seed}. Effective sample size ${result.effective_sample_size.toFixed(0)}.`,
                  "Drag, friction and thrust start from log-normal guesses with the spread you set.",
                  "Doubt removed compares the range with the starting guess. It is not proof the value is right.",
                ]}
              />
            </>
          )}
          {previews.map((data) => (
            <RunsPreview
              key={`${data === training ? "training" : "held"}-${data.filename}`}
              data={data}
              title={data === training ? "Loaded runs" : "Loaded check runs"}
            />
          ))}
          {training &&
            training.rows.length >= 5 &&
            new Set(training.rows.map((r) => r.mass_kg ?? values.mass / 1000)).size === 1 && (
              <Fold title="Are the runs steady?">
                <RepeatRunControl times={training.rows.map((r) => r.time_s)} />
              </Fold>
            )}
        </div>
      </Panel>
      <Panel
        title="Saved results"
        description="Tick up to five to see them side by side. Opening one loads its inputs; nothing is run again."
        bodyClassName="space-y-6 p-4 pt-3"
      >
        {studies.isPending ? (
          <Skeleton className="h-16" />
        ) : studies.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {studies.error.message}{" "}
            <Button size="sm" variant="link" onClick={() => void studies.refetch()}>
              Retry
            </Button>
          </p>
        ) : !studies.data.length ? (
          <p className="text-sm text-muted-foreground">
            None yet. Every calibration is saved here automatically.
          </p>
        ) : (
          <ul className="text-sm">
            {studies.data.map((study) => {
              const picked = compareIds.includes(study.study_id);
              const when = new Date(study.created_at).toLocaleString("en-GB");
              return (
                <li
                  key={study.study_id}
                  className="flex items-center gap-3 border-t border-border py-2.5 first:border-0"
                >
                  <input
                    type="checkbox"
                    checked={picked}
                    disabled={!picked && compareIds.length >= MAX_COMPARE}
                    onChange={(event) =>
                      setCompareIds((ids) =>
                        event.target.checked
                          ? [...ids, study.study_id].slice(0, MAX_COMPARE)
                          : ids.filter((id) => id !== study.study_id),
                      )
                    }
                    aria-label={`Compare the result from ${when}`}
                  />
                  <div className="min-w-0 flex-1">
                    <p>
                      {study.medians
                        ? `Drag area ${(study.medians.cda_m2 * 10000).toFixed(1)} cm², rolling ${study.medians.crr.toFixed(3)}`
                        : "No summary stored"}
                    </p>
                    <p className="truncate text-xs text-text-3">
                      {when}, {study.n_runs} runs
                      {study.n_held_out ? `, ${study.n_held_out} kept back` : ""}
                      {study.source_labels.length ? `, ${study.source_labels.join(", ")}` : ""}
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={open.isPending || fit.isPending || upload.isPending}
                    onClick={() => open.mutate(study.study_id)}
                  >
                    Open
                  </Button>
                </li>
              );
            })}
          </ul>
        )}
        {open.isError && (
          <p role="alert" className="text-xs text-destructive">
            {open.error.message}
          </p>
        )}
        {compareIds.length > 0 && (
          <section aria-label="Saved results side by side" className="space-y-4">
            {comparison.isPending ? (
              <Skeleton className="h-28" />
            ) : comparison.isError ? (
              <p role="alert" className="text-xs text-destructive">
                {comparison.error.message}{" "}
                <Button size="sm" variant="link" onClick={() => void comparison.refetch()}>
                  Retry
                </Button>
              </p>
            ) : (
              <>
                <DataTable
                  data={comparisonRows(comparison.data)}
                  columns={COMPARISON_COLUMNS}
                  label="Saved results side by side"
                  empty="No selected study could be loaded."
                />
                {comparison.data
                  .filter((study) => study.results.held_out.length > 0)
                  .map((study) => (
                    <Fold
                      key={study.study.study_id}
                      title={`${new Date(study.study.created_at).toLocaleString("en-GB")}: ${
                        study.results.held_out.filter(
                          (row) => row.measured_s >= row.p05_s && row.measured_s <= row.p95_s,
                        ).length
                      } of ${study.results.held_out.length} check runs inside the range`}
                    >
                      <PredictiveDiagnostics rows={study.results.held_out} />
                    </Fold>
                  ))}
                <Notes
                  title="Reading this table"
                  items={[
                    "Only studies checked against the same runs can be compared with each other.",
                    "Not evaluated means no check runs were given. It does not mean zero error.",
                  ]}
                />
              </>
            )}
          </section>
        )}
      </Panel>
    </div>
  );
}

function RunsPreview({ data, title }: { data: TimingPreview; title: string }) {
  const flagged = outlierRowIndices(data.rows.length, data.outlier_indices);
  return (
    <Fold
      title={`${title} (${data.rows.length})`}
      aside={
        flagged.length > 0 ? (
          <span className="text-risk">{flagged.length} look unusual</span>
        ) : undefined
      }
    >
      <div className="space-y-3 text-xs">
        {data.warnings.map((w) => (
          <p key={w} className="text-risk">
            {w}
          </p>
        ))}
        <Table aria-label={title}>
          <thead className="text-muted-foreground">
            <tr>
              <th scope="col" className="py-1.5 text-left font-normal">
                Run
              </th>
              <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                Time, s
              </th>
              <th scope="col" className="py-1.5 pl-4 text-right font-normal">
                Mass, g
              </th>
            </tr>
          </thead>
          <tbody>
            {data.rows.map((r, index) => (
              <tr key={`${index}-${r.run_no}`} className="border-t border-border">
                <td className="py-2">
                  {r.run_no}
                  {r.lane && `, lane ${r.lane}`}
                  {flagged.includes(index) && (
                    <span
                      className="ml-2 text-risk"
                      title="Far from the middle of the other times. It is kept and used."
                    >
                      unusual, still used
                    </span>
                  )}
                </td>
                <td className="py-2 pl-4 text-right">{r.time_s.toFixed(3)}</td>
                <td className="py-2 pl-4 text-right">
                  {r.mass_kg == null ? "as entered" : (r.mass_kg * 1000).toFixed(1)}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
        {!data.outliersKnown && (
          <p className="text-text-3">Unusual runs are not marked for a saved result.</p>
        )}
      </div>
    </Fold>
  );
}
