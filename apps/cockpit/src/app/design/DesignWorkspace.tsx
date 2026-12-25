"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Warning as AlertTriangle,
  Cube as Box,
  FileArrowUp as FileUp,
} from "@phosphor-icons/react";
import dynamic from "next/dynamic";
import { toast } from "sonner";
import { useCallback, useMemo, useRef, useState } from "react";
import {
  Button,
  EmptyState,
  IconButton,
  Skeleton,
  ViewerFallback,
} from "@/components/ui/primitives";
import type { CameraPreset } from "@/components/viewer/types";
import { DesignControls } from "@/components/viewer/design/DesignControls";
import { DesignSidebar } from "./DesignSidebar";
import { measure as measureBetween } from "@/components/viewer/design/designMath";
import { MeasureHud } from "@/components/viewer/design/MeasureHud";
import {
  cameraBus,
  type Frame,
  type MeasurePoint,
  type MeasureState,
  type ViewMode,
} from "@/components/viewer/design/types";
import { useFloatingPanel } from "@/components/ui/floating-panel";
import { useDesignModel } from "@/components/viewer/design/useDesignModel";
import { listDesigns } from "@/lib/api/design";
import { type LoadedModel, loadGlb } from "@/lib/gltf";
import { useReducedMotion } from "@/lib/motion";
import { cn } from "@/lib/utils";

const DesignScene = dynamic(
  () => import("@/components/viewer/design/DesignScene").then((m) => m.DesignScene),
  { ssr: false, loading: ViewerFallback },
);
const DesignCompare = dynamic(
  () => import("@/components/viewer/design/DesignCompare").then((m) => m.DesignCompare),
  { ssr: false, loading: ViewerFallback },
);

export function DesignWorkspace({ designId }: { designId?: string }) {
  const designs = useQuery({ queryKey: ["designs"], queryFn: listDesigns, staleTime: 60_000 });
  const [local, setLocal] = useState<LoadedModel | null>(null);
  const activeId = local ? null : (designId ?? designs.data?.[0]?.design_id ?? null);
  const remote = useDesignModel(activeId);
  const model = local ?? remote.model;
  const geometry = local ? null : remote.geometry;
  const loading = !local && remote.loading;

  const [selected, setSelected] = useState<string | null>(null);
  const [hidden, setHidden] = useState<ReadonlySet<string>>(() => new Set());
  const [preset, setPreset] = useState<CameraPreset>("iso");
  const [nonce, setNonce] = useState(0);
  const [mode, setMode] = useState<ViewMode>("studio");
  const [explode, setExplode] = useState(0);
  const [turntable, setTurntable] = useState(false);
  const [dimensions, setDimensions] = useState(false);
  const [section, setSection] = useState<number | null>(null);
  const [measureOn, setMeasureOn] = useState(false);
  const [measureState, setMeasureState] = useState<MeasureState | null>(null);
  const [compareOn, setCompareOn] = useState(false);
  const [deviationOn, setDeviationOn] = useState(false);
  const [compareId, setCompareId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadingLocal, setLoadingLocal] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const snapshot = useRef<(() => string | null) | null>(null);
  const bus = useMemo(() => cameraBus(), []);
  const reducedMotion = useReducedMotion();
  const cube = useFloatingPanel("design-cube");

  const compareOptions = useMemo(
    () => (designs.data ?? []).filter((design) => design.design_id !== activeId),
    [designs.data, activeId],
  );
  const compareActive = compareOn && compareOptions.length > 0;
  // Beside a second car the list starts closed, so it covers neither.
  const partsAlone = useFloatingPanel("design-parts");
  const partsComparing = useFloatingPanel("design-parts-comparing", false);
  const parts = compareActive ? partsComparing : partsAlone;
  const effectiveCompareId = compareActive
    ? compareId && compareId !== activeId
      ? compareId
      : (compareOptions[0]?.design_id ?? null)
    : null;
  const comparison = useDesignModel(effectiveCompareId);

  const frame = useMemo<Frame | null>(
    () =>
      model
        ? {
            center: model.bounds.center,
            radius: Math.max(model.extents.x, model.extents.y, model.extents.z) / 2,
          }
        : null,
    [model],
  );

  const measurement = measureState?.b
    ? measureBetween(measureState.a.point, measureState.b.point)
    : null;
  const busy = loading || loadingLocal || designs.isLoading;

  const open = useCallback(async (file: File) => {
    setError(null);
    if (!/\.glb$/i.test(file.name)) {
      setError(
        "Only binary glTF (.glb) is supported for display. Use STEP/native CAD for geometry checks.",
      );
      return;
    }
    setLoadingLocal(true);
    try {
      const loaded = await loadGlb(file);
      setLocal(loaded);
      setSelected(null);
      setMeasureState(null);
      setMeasureOn(false);
      setCompareOn(false);
      setNonce((value) => value + 1);
    } catch (cause) {
      setError(
        `Could not read ${file.name}: ${cause instanceof Error ? cause.message : String(cause)}`,
      );
    } finally {
      setLoadingLocal(false);
    }
  }, []);

  const choosePreset = (next: CameraPreset) => {
    setPreset(next);
    setNonce((value) => value + 1);
  };

  const addMeasurePoint = useCallback((point: MeasurePoint) => {
    setMeasureState((previous) => {
      if (!previous || previous.b) return { a: point, b: null };
      return { a: previous.a, b: point };
    });
  }, []);

  const toggleMeasure = () => {
    if (measureOn) {
      setMeasureOn(false);
      setMeasureState(null);
    } else {
      setMeasureOn(true);
    }
  };

  const registerSnapshot = useCallback((capture: (() => string | null) | null) => {
    snapshot.current = capture;
  }, []);

  const takeSnapshot = () => {
    const capture = snapshot.current;
    if (!capture) {
      setError("Snapshot is unavailable until the model has rendered.");
      return;
    }
    const url = capture();
    if (!url) {
      setError("The renderer could not produce a snapshot.");
      return;
    }
    const link = document.createElement("a");
    link.href = url;
    link.download = `${activeId ?? "design"}-${mode}-${new Date()
      .toISOString()
      .replace(/[:.]/g, "-")}.png`;
    link.click();
    toast.success("Snapshot saved", { description: link.download });
  };

  const toggleCompare = () => {
    if (compareOn) {
      setCompareOn(false);
      setDeviationOn(false);
      return;
    }
    if (compareOptions.length === 0) return;
    setCompareId(compareOptions[0]?.design_id ?? null);
    setCompareOn(true);
  };

  return (
    <div
      className={cn(
        "relative h-full overflow-hidden rounded-b-xl",
        dragOver && "ring-2 ring-primary ring-inset",
      )}
      onDragOver={(event) => {
        event.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragOver(false);
        const file = event.dataTransfer.files[0];
        if (file) void open(file);
      }}
    >
      <div className="absolute inset-0">
        {model && frame ? (
          compareActive && comparison.model ? (
            <DesignCompare
              primary={model}
              comparison={comparison.model}
              primaryLabel={activeId ?? model.fileName}
              comparisonLabel={effectiveCompareId ?? "comparison"}
              frame={frame}
              mode={mode}
              selected={selected}
              onSelect={setSelected}
              preset={preset}
              presetNonce={nonce}
              explode={explode}
              turntable={turntable}
              dimensions={dimensions}
              deviationOn={deviationOn}
              onDeviationClose={() => setDeviationOn(false)}
              measureOn={measureOn}
              measure={measureState}
              onMeasurePoint={addMeasurePoint}
              onSnapshot={registerSnapshot}
              bus={bus}
              reducedMotion={reducedMotion}
            />
          ) : (
            <DesignScene
              id="primary"
              model={model}
              frame={frame}
              mode={mode}
              selected={selected}
              hidden={hidden}
              onSelect={setSelected}
              preset={preset}
              presetNonce={nonce}
              explode={explode}
              turntable={turntable}
              dimensions={dimensions}
              section={section}
              measureOn={measureOn}
              measure={measureState}
              onMeasurePoint={addMeasurePoint}
              onSnapshot={registerSnapshot}
              bus={bus}
              reducedMotion={reducedMotion}
            />
          )
        ) : busy ? (
          <Skeleton className="h-full" />
        ) : remote.error ? (
          <EmptyState icon={<AlertTriangle size={20} />} title="Could not load the design">
            {remote.error}
            <div className="mt-3">
              <Button onClick={() => input.current?.click()}>
                <FileUp /> Import GLB instead
              </Button>
            </div>
          </EmptyState>
        ) : (
          <EmptyState
            icon={<Box size={20} />}
            title="No car model loaded"
            action={
              <Button variant="primary" onClick={() => input.current?.click()}>
                <FileUp /> Import GLB
              </Button>
            }
          >
            {designs.isError
              ? "The local API is unreachable, so imported designs cannot be listed. Drop a .glb here or start daedalus-api."
              : "Drop a .glb here or import one. GLB is for display and part selection; CFD and rule checks need the STEP or native CAD file."}
          </EmptyState>
        )}
      </div>
      {measureOn && (
        <MeasureHud
          state={measureState}
          onClear={() => setMeasureState(null)}
          onClose={toggleMeasure}
        />
      )}

      {compareActive && !comparison.model && (
        <div className="pointer-events-none absolute bg-popover/95 shadow-float top-16 right-3 z-10 rounded-lg px-2.5 py-1.5 text-xs text-muted-foreground">
          {comparison.error
            ? `Comparison failed: ${comparison.error}`
            : "Loading comparison design…"}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="absolute bg-popover/95 shadow-float top-16 left-1/2 z-20 flex max-w-lg -translate-x-1/2 items-center gap-2 rounded-lg px-3 py-2 text-xs text-danger"
        >
          <AlertTriangle size={13} /> {error}
          <button
            type="button"
            onClick={() => setError(null)}
            className="ml-2 text-xs text-muted-foreground underline"
          >
            dismiss
          </button>
        </div>
      )}

      <div className="pointer-events-none absolute top-3 left-4 flex items-center gap-1 rounded-lg bg-popover/90 py-0.5 pr-0.5 pl-3 text-sm">
        <span className="tabular">
          {model
            ? [
                geometry?.length_m ?? model.extents.x,
                geometry?.width_m ?? model.extents.z,
                geometry?.height_m ?? model.extents.y,
              ]
                .map((v) => (v * 1000).toFixed(1))
                .join(" × ")
            : "No car"}
          {model && <span className="text-text-2"> mm</span>}
        </span>
        <IconButton
          className="pointer-events-auto"
          aria-label="Open a GLB file"
          title="Open a GLB file"
          disabled={busy}
          onClick={() => input.current?.click()}
        >
          <FileUp />
        </IconButton>
        <input
          ref={input}
          type="file"
          accept=".glb,model/gltf-binary"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void open(file);
            event.target.value = "";
          }}
        />
      </div>
      {model && frame && (
        <>
          <DesignSidebar
            key={compareActive ? "comparing" : "single"}
            model={model}
            geometry={geometry}
            selected={selected}
            onSelect={setSelected}
            hidden={hidden}
            onHiddenChange={setHidden}
            left={compareActive}
          />
          <div className="pointer-events-none absolute inset-x-4 bottom-4">
            <DesignControls
              partsOn={parts.open}
              onParts={parts.toggle}
              cubeOn={cube.open}
              onCube={cube.toggle}
              mode={mode}
              onMode={setMode}
              preset={preset}
              onPreset={choosePreset}
              explode={explode}
              onExplode={setExplode}
              turntable={turntable}
              onTurntable={() => setTurntable((value) => !value)}
              dimensions={dimensions}
              onDimensions={() => setDimensions((value) => !value)}
              section={section}
              onSection={setSection}
              measureOn={measureOn}
              onMeasure={toggleMeasure}
              onSnapshot={takeSnapshot}
              compareOn={compareActive}
              onCompare={toggleCompare}
              deviationOn={deviationOn}
              onDeviation={() => setDeviationOn((value) => !value)}
              compareId={effectiveCompareId}
              onCompareId={setCompareId}
              compareOptions={compareOptions}
              busy={busy}
            />
          </div>
        </>
      )}
      {measureOn && measurement && (
        <span className="sr-only" aria-live="polite">
          Measured {(measurement.distance * 1000).toFixed(1)} millimetres.
        </span>
      )}
    </div>
  );
}
