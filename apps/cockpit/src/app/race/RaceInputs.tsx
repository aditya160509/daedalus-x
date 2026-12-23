"use client";

import { FileArrowUp as FileUp, ArrowCounterClockwise as RotateCcw } from "@phosphor-icons/react";
import { useRef } from "react";
import { PresetPanel } from "@/components/race/PresetPanel";
import { SliderField } from "@/components/race/SliderField";
import { SweepSparkline } from "@/components/race/SweepSparkline";
import type { RacePreset } from "@/components/race/presets";
import { WHAT_IF_DOMAINS, type WhatIfCurves, type WhatIfParam } from "@/components/race/whatIf";
import { AdvancedFields } from "@/components/ui/advanced-fields";
import { Button } from "@/components/ui/button";
import { NumberField, Panel, ProvenanceBadge, SegmentedControl } from "@/components/ui/primitives";
import { Stat, StatRow } from "@/components/ui/stat";
import { useNominalRace } from "@/lib/nominal";
import { estimateThrust, impulse, parseThrustCsv, type ThrustTrace } from "@/lib/thrust";
import type { CarParamsUi, ThrustSource } from "./raceInputsState";

const MODELS = [
  { value: "M2", label: "With drag and friction" },
  { value: "M1", label: "Thrust only" },
] as const;

const SWEEP_PARAMS = ["massG", "cdaCm2", "crr"] as const satisfies ReadonlyArray<
  Exclude<WhatIfParam, "thrustScale">
>;

const FIELD: Record<WhatIfParam, { label: string; unit: string; step: number }> = {
  massG: { label: "Mass", unit: "g", step: 0.5 },
  cdaCm2: { label: "Drag area", unit: "cm²", step: 0.5 },
  crr: { label: "Rolling", unit: "", step: 0.005 },
  thrustScale: { label: "Thrust scale", unit: "×", step: 0.05 },
};

export function RaceInputs({
  model,
  onModel,
  car,
  onCar,
  thrustScale,
  onThrustScale,
  source,
  onSource,
  onFileError,
  curves,
  running,
  sweep,
  thrustProvenance,
  presets,
  presetNote,
  onAddPreset,
  onRenamePreset,
  onDeletePreset,
  onApplyPreset,
}: {
  model: "M1" | "M2";
  onModel: (m: "M1" | "M2") => void;
  car: CarParamsUi;
  onCar: (patch: Partial<CarParamsUi>) => void;
  thrustScale: number;
  onThrustScale: (v: number) => void;
  source: ThrustSource;
  onSource: (s: ThrustSource) => void;
  onFileError: (message: string | null) => void;
  curves: WhatIfCurves;
  running: WhatIfParam | null;
  sweep: (param: WhatIfParam) => void;
  thrustProvenance: "estimated" | "measured";
  presets: RacePreset[];
  presetNote: string | null;
  onAddPreset: (preset: RacePreset) => void;
  onRenamePreset: (id: string, name: string) => void;
  onDeletePreset: (id: string) => void;
  onApplyPreset: (preset: RacePreset) => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const nominal = useNominalRace();
  const trace = source.kind === "estimate" ? estimateThrust(source.params) : source.trace;

  const importFile = async (file: File) => {
    onFileError(null);
    try {
      const parsed: ThrustTrace = parseThrustCsv(await file.text());
      onSource({ kind: "file", name: file.name, trace: parsed, provenance: "estimated" });
    } catch (cause) {
      onFileError(cause instanceof Error ? cause.message : "Could not read file");
    }
  };

  const current = {
    massG: car.massG,
    cdaCm2: car.cdaCm2,
    crr: car.crr,
    tetherN: car.tetherN,
    thrustScale,
    trackM: car.trackM,
    rho: car.rho,
    model,
  };

  return (
    <div className="flex flex-col gap-3">
      <Panel
        title="The car"
        description="Starts from the shared default car. Everything here is an assumption until you measure it."
        bodyClassName="space-y-5 p-4 pt-2"
        className="shrink-0"
      >
        <SegmentedControl
          label="Forces to include"
          value={model}
          onChange={onModel}
          options={MODELS}
        />
        {SWEEP_PARAMS.map((param) => {
          const f = FIELD[param];
          const value = car[param];
          return (
            <div key={param}>
              <SliderField
                id={`race-${param}`}
                label={f.label}
                unit={f.unit}
                value={value}
                min={WHAT_IF_DOMAINS[param].min}
                max={WHAT_IF_DOMAINS[param].max}
                step={f.step}
                onChange={(v) => onCar({ [param]: v })}
                onCommit={() => sweep(param)}
              />
              {curves[param] && (
                <SweepSparkline
                  curve={curves[param]}
                  current={value}
                  running={running === param}
                  label={f.label}
                />
              )}
            </div>
          );
        })}
        <AdvancedFields>
          <div className="space-y-4">
            <div>
              <SliderField
                id="race-thrustScale"
                label={FIELD.thrustScale.label}
                unit={FIELD.thrustScale.unit}
                value={thrustScale}
                min={WHAT_IF_DOMAINS.thrustScale.min}
                max={WHAT_IF_DOMAINS.thrustScale.max}
                step={FIELD.thrustScale.step}
                onChange={onThrustScale}
                onCommit={() => sweep("thrustScale")}
              />
              {curves.thrustScale && (
                <SweepSparkline
                  curve={curves.thrustScale}
                  current={thrustScale}
                  running={running === "thrustScale"}
                  label={FIELD.thrustScale.label}
                />
              )}
            </div>
            {model === "M2" && (
              <NumberField
                id="race-tether"
                label="Tether drag"
                unit="N"
                value={car.tetherN ?? 0}
                min={0}
                max={2}
                step={0.001}
                onChange={(v) => onCar({ tetherN: v })}
              />
            )}
            <NumberField
              id="race-track"
              label="Track"
              unit="m"
              value={car.trackM}
              min={1}
              max={100}
              step={0.5}
              onChange={(v) => onCar({ trackM: v })}
            />
            <NumberField
              id="race-rho"
              label="Air density"
              unit="kg/m³"
              value={car.rho}
              min={0.5}
              max={1.5}
              step={0.001}
              onChange={(v) => onCar({ rho: v })}
            />
          </div>
        </AdvancedFields>
      </Panel>

      <Panel
        title="The push"
        actions={
          <ProvenanceBadge
            value={thrustProvenance}
            title={source.kind === "file" ? source.name : "An assumed curve, not a measured one"}
          />
        }
        bodyClassName="space-y-4 p-4 pt-2"
        className="shrink-0"
      >
        <StatRow>
          <Stat size="sm" label="Total push" value={impulse(trace).toFixed(2)} unit="N·s" />
          <Stat size="sm" label="Peak" value={Math.max(...trace.force_n).toFixed(0)} unit="N" />
          <Stat size="sm" label="Lasts" value={(trace.t_s.at(-1) ?? 0).toFixed(2)} unit="s" />
        </StatRow>
        {source.kind === "file" && (
          <div className="space-y-2 text-xs">
            <p className="truncate" title={source.name}>
              From {source.name}
            </p>
            <label className="flex items-center gap-2 text-text-2">
              <input
                type="checkbox"
                checked={source.provenance === "measured"}
                onChange={(event) =>
                  onSource({
                    ...source,
                    provenance: event.target.checked ? "measured" : "estimated",
                  })
                }
              />
              Measured with a calibrated load cell
            </label>
          </div>
        )}
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="secondary"
            title="Two columns: time in seconds, force in newtons"
            onClick={() => fileInput.current?.click()}
          >
            <FileUp /> {source.kind === "estimate" ? "Use a measured curve" : "Replace file"}
          </Button>
          {source.kind === "file" && nominal.data && (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                onSource(nominal.data.thrust);
                onFileError(null);
              }}
            >
              <RotateCcw /> Back to default
            </Button>
          )}
        </div>
        <input
          ref={fileInput}
          type="file"
          accept=".csv,.txt,text/csv"
          className="hidden"
          onChange={(event) => {
            const f = event.target.files?.[0];
            if (f) void importFile(f);
            event.target.value = "";
          }}
        />
      </Panel>

      <PresetPanel
        presets={presets}
        note={presetNote}
        current={current}
        onAdd={onAddPreset}
        onRename={onRenamePreset}
        onDelete={onDeletePreset}
        onApply={onApplyPreset}
      />
    </div>
  );
}
