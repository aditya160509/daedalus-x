"use client";

import { useEffect, useRef, useState } from "react";
import type { Design, DesignHandlers, DesignView } from "@/scene/design/createDesign";
import type { DesignSceneProps } from "./types";
import { useFloatingPanel } from "@/components/ui/floating-panel";
import { ViewCube } from "./ViewCube";

/**
 * Display-mesh design viewer. Dimensions and measurements are labelled approximate because
 * they come from the tessellated GLB, not canonical CAD.
 */
export function DesignScene(props: DesignSceneProps) {
  const { id, model, frame, bus, onSnapshot, reducedMotion, preset, presetNonce } = props;
  const canvas = useRef<HTMLCanvasElement>(null);
  const cube = useRef<HTMLDivElement>(null);
  const cubePanel = useFloatingPanel("design-cube");
  const [design, setDesign] = useState<Design | null>(null);
  const [error, setError] = useState<string | null>(null);
  const callbacks = useRef(props);
  useEffect(() => {
    callbacks.current = props;
  });

  useEffect(() => {
    const el = canvas.current;
    if (!el) return undefined;
    let live = true;
    let made: Design | null = null;
    const handlers: DesignHandlers = {
      onSelect: (uuid) => callbacks.current.onSelect(uuid),
      onMeasurePoint: (point) => callbacks.current.onMeasurePoint(point),
      onPose: (pose) => bus.publish(id, pose),
      onTurn: (matrix) => cube.current?.style.setProperty("transform", matrix),
    };
    void (async () => {
      try {
        const { createDesign } = await import("@/scene/design/createDesign");
        if (!live) return;
        const next = await createDesign(el, model, frame, handlers, id === "primary");
        if (!live) {
          next.dispose();
          return;
        }
        made = next;
        setDesign(next);
      } catch (reason) {
        if (live) setError(reason instanceof Error ? reason.message : String(reason));
      }
    })();
    return () => {
      live = false;
      setDesign(null);
      made?.dispose();
    };
  }, [bus, frame, id, model]);

  useEffect(() => design?.setMode(props.mode), [design, props.mode]);
  useEffect(() => design?.setHidden(props.hidden), [design, props.hidden]);
  useEffect(() => design?.setSelected(props.selected), [design, props.selected]);
  useEffect(
    () => design?.setExplode(props.explode, reducedMotion),
    [design, props.explode, reducedMotion],
  );
  useEffect(() => design?.setSection(props.section ?? null), [design, props.section]);
  useEffect(() => design?.setDimensions(props.dimensions), [design, props.dimensions]);
  useEffect(() => design?.setMeasure(props.measure), [design, props.measure]);
  useEffect(() => design?.setMeasuring(props.measureOn), [design, props.measureOn]);
  useEffect(() => design?.setDeviation(props.deviation ?? null), [design, props.deviation]);
  useEffect(
    () => design?.setTurntable(props.turntable && !reducedMotion),
    [design, props.turntable, reducedMotion],
  );
  // A repeated click on the same preset frames the car again.
  // oxlint-disable-next-line react/exhaustive-effect-dependencies
  useEffect(() => design?.view(preset, reducedMotion), [design, preset, presetNonce]);
  useEffect(
    () => bus.subscribe((owner, pose) => owner !== id && design?.setPose(pose)),
    [bus, design, id],
  );
  useEffect(() => {
    if (!design || !onSnapshot) return undefined;
    onSnapshot(design.snapshot);
    return () => onSnapshot(null);
  }, [design, onSnapshot]);

  const look = (view: DesignView) => design?.view(view, reducedMotion);
  return (
    <div className="relative size-full overflow-hidden">
      <canvas
        ref={canvas}
        aria-label="3D view of the car"
        className="block size-full touch-none"
        style={{ cursor: props.measureOn ? "crosshair" : "grab" }}
      />
      <ViewCube ref={cube} shown={cubePanel.open} onView={look} />
      {error && (
        <p role="alert" className="absolute inset-0 grid place-items-center text-sm text-risk">
          The 3D view could not start: {error}
        </p>
      )}
    </div>
  );
}
