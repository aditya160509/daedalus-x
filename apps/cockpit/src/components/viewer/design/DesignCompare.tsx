"use client";

import { useMemo } from "react";
import type { CameraPreset } from "../types";
import { compareParts, deviationRender, deviationColor, modelPartMeshes } from "./deviation";
import { FloatingPanel } from "@/components/ui/floating-panel";
import { DesignScene } from "./DesignScene";
import type { CameraBus, Frame, MeasurePoint, MeasureState, ViewMode } from "./types";
import { partName } from "@/lib/names";
import type { LoadedModel } from "@/lib/gltf";

/** Side-by-side designs sharing one orbit bus. The left canvas owns turntable, measure and capture. */
export function DesignCompare({
  primary,
  comparison,
  primaryLabel,
  comparisonLabel,
  frame,
  mode,
  selected,
  onSelect,
  preset,
  presetNonce,
  explode,
  turntable,
  dimensions,
  deviationOn,
  onDeviationClose,
  measureOn,
  measure,
  onMeasurePoint,
  onSnapshot,
  bus,
  reducedMotion,
}: {
  primary: LoadedModel;
  comparison: LoadedModel;
  primaryLabel: string;
  comparisonLabel: string;
  frame: Frame;
  mode: ViewMode;
  selected: string | null;
  onSelect: (uuid: string | null) => void;
  preset: CameraPreset;
  presetNonce: number;
  explode: number;
  turntable: boolean;
  dimensions: boolean;
  deviationOn: boolean;
  onDeviationClose: () => void;
  measureOn: boolean;
  measure: MeasureState | null;
  onMeasurePoint: (point: MeasurePoint) => void;
  onSnapshot: (capture: (() => string | null) | null) => void;
  bus: CameraBus;
  reducedMotion: boolean;
}) {
  const report = useMemo(
    () =>
      deviationOn ? compareParts(modelPartMeshes(primary), modelPartMeshes(comparison)) : null,
    [deviationOn, primary, comparison],
  );
  const render = useMemo(
    () => (report?.status === "ok" ? deviationRender(report) : null),
    [report],
  );

  return (
    <div className="grid h-full grid-cols-2 gap-px bg-border">
      <div className="relative min-h-0">
        <DesignScene
          id="primary"
          model={primary}
          frame={frame}
          mode={mode}
          selected={selected}
          onSelect={onSelect}
          preset={preset}
          presetNonce={presetNonce}
          explode={explode}
          turntable={turntable}
          dimensions={dimensions}
          measureOn={measureOn}
          measure={measure}
          onMeasurePoint={onMeasurePoint}
          onSnapshot={onSnapshot}
          bus={bus}
          reducedMotion={reducedMotion}
        />
        <StageTag label="A" name={primaryLabel} />
      </div>
      <div className="relative min-h-0">
        <DesignScene
          id="comparison"
          model={comparison}
          frame={frame}
          mode={mode}
          selected={null}
          onSelect={() => {}}
          preset={preset}
          presetNonce={presetNonce}
          explode={explode}
          turntable={false}
          dimensions={dimensions}
          deviation={render}
          measureOn={false}
          measure={null}
          onMeasurePoint={() => {}}
          bus={bus}
          reducedMotion={reducedMotion}
        />
        <StageTag label="B" name={comparisonLabel} />
        {report && <DeviationLegend report={report} onClose={onDeviationClose} />}
      </div>
    </div>
  );
}

function DeviationLegend({
  report,
  onClose,
}: {
  report: ReturnType<typeof compareParts>;
  onClose: () => void;
}) {
  if (report.status === "rejected") {
    return (
      <FloatingPanel
        id="design-deviation"
        title="No difference to show"
        className="top-3 right-3 w-64 text-xs"
        onClose={onClose}
      >
        <p className="px-4 pb-4 text-text-2">{report.reason}</p>
      </FloatingPanel>
    );
  }
  const stops = [-1, -0.5, 0, 0.5, 1].map((t) => {
    const [r, g, b] = deviationColor(t * report.rangeMm, report.rangeMm);
    return `rgb(${Math.round(r * 255)} ${Math.round(g * 255)} ${Math.round(b * 255)})`;
  });
  const changed = [
    ...new Set(
      report.parts
        .filter((part) => part.deviationMm.some((mm) => Math.abs(mm) > report.toleranceMm))
        .map((part) => partName(part.label)),
    ),
  ];
  const unmatched = report.referenceOnly.length + report.candidateOnly.length;
  return (
    <FloatingPanel
      id="design-deviation"
      title="Difference, B against A"
      className="top-3 right-3 w-64 text-xs"
      onClose={onClose}
    >
      <div className="px-4 pb-4">
        <div
          className="mt-1.5 h-2 rounded-sm"
          style={{ background: `linear-gradient(90deg, ${stops.join(", ")})` }}
          aria-hidden
        />
        <div className="mt-0.5 flex justify-between tabular text-muted-foreground">
          <span>−{report.rangeMm} mm removed</span>
          <span>0</span>
          <span>+{report.rangeMm} mm added</span>
        </div>
        <p className="mt-2 text-text-2">
          {changed.length ? `Changed: ${changed.join(", ")}` : "No part differs."}
        </p>
        {unmatched > 0 && (
          <p className="mt-1 text-risk">
            {unmatched} {unmatched === 1 ? "part is" : "parts are"} in only one of the two cars.
          </p>
        )}
      </div>
    </FloatingPanel>
  );
}

function StageTag({ label, name }: { label: string; name: string }) {
  return (
    <div className="pointer-events-none absolute top-16 left-4 flex items-center gap-2 rounded-lg bg-popover/90 px-2.5 py-1.5 text-xs">
      <span className="flex size-4 items-center justify-center rounded-sm bg-brand/15 text-brand">
        {label}
      </span>
      <span className="text-text-2">{name}</span>
    </div>
  );
}
