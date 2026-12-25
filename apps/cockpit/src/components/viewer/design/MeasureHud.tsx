"use client";

import { FloatingPanel } from "@/components/ui/floating-panel";
import { Button } from "@/components/ui/primitives";
import { measure } from "./designMath";
import type { MeasureState } from "./types";

/** Readout for the two-point measure tool. Every number comes from snapped display vertices. */
export function MeasureHud({
  state,
  onClear,
  onClose,
}: {
  state: MeasureState | null;
  onClear: () => void;
  onClose: () => void;
}) {
  const result = state?.b ? measure(state.a.point, state.b.point) : null;
  return (
    <FloatingPanel
      id="design-measure"
      title="Measure"
      className="top-16 left-4 w-60"
      onClose={onClose}
      actions={
        state && (
          <Button variant="ghost" onClick={onClear} className="h-6 px-2 text-xs">
            Clear
          </Button>
        )
      }
    >
      <div className="px-4 pb-4">
        {!state && <p className="text-xs text-text-2">Click a point on the car to start.</p>}
        {state && !state.b && (
          <p className="text-xs text-text-2">Click a second point to finish.</p>
        )}
        {result && (
          <dl
            title="Read from the display model, so good to about 0.1 mm"
            className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs"
          >
            <dt className="text-muted-foreground">Distance</dt>
            <dd className="tabular text-right text-risk">
              {(result.distance * 1000).toFixed(1)} mm
            </dd>
            <dt className="text-muted-foreground">Δx</dt>
            <dd className="tabular text-right text-text-2">{(result.dx * 1000).toFixed(1)} mm</dd>
            <dt className="text-muted-foreground">Δy</dt>
            <dd className="tabular text-right text-text-2">{(result.dy * 1000).toFixed(1)} mm</dd>
            <dt className="text-muted-foreground">Δz</dt>
            <dd className="tabular text-right text-text-2">{(result.dz * 1000).toFixed(1)} mm</dd>
          </dl>
        )}
      </div>
    </FloatingPanel>
  );
}
