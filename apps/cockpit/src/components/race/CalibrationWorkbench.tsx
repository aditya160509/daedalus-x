"use client";

import { lazy, Suspense, useState } from "react";
import { SegmentedControl, Skeleton } from "@/components/ui/primitives";
import { PhysicalReadings } from "./PhysicalReadings";
import { CalibrationPanel } from "./CalibrationPanel";

const PairedTimingPanel = lazy(() =>
  import("./PairedTimingPanel").then((m) => ({ default: m.PairedTimingPanel })),
);

export function CalibrationWorkbench() {
  const [view, setView] = useState<"model" | "paired" | "measurements">("model");
  return (
    <div className="space-y-3">
      <SegmentedControl
        label="Calibration view"
        value={view}
        onChange={setView}
        options={[
          { value: "model", label: "From timed runs" },
          { value: "paired", label: "Is the new car faster?" },
          { value: "measurements", label: "Record a measurement" },
        ]}
      />
      <Suspense fallback={<Skeleton className="h-72" />}>
        {view === "model" && <CalibrationPanel />}
        {view === "paired" && <PairedTimingPanel />}
        {view === "measurements" && <PhysicalReadings />}
      </Suspense>
    </div>
  );
}
