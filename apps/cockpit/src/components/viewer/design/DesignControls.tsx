"use client";

import { IconButton } from "@/components/ui/primitives";
import { CAMERA_PRESETS, type CameraPreset } from "@/components/viewer/types";
import { type DesignSummary } from "@/lib/api/design";
import {
  ArrowClockwise,
  ArrowsOutLineHorizontal,
  Camera,
  Crosshair,
  Cube,
  GitDiff,
  type Icon,
  ListBullets,
  Ruler,
  Scan,
  Scissors,
  Selection,
} from "@phosphor-icons/react";
import { useState } from "react";
import type { ViewMode } from "./types";

/** Every viewport tool in one floating dock. A tool with an amount opens its slider above the dock. */
export function DesignControls({
  partsOn,
  onParts,
  cubeOn,
  onCube,
  mode,
  onMode,
  preset,
  onPreset,
  explode,
  onExplode,
  turntable,
  onTurntable,
  dimensions,
  onDimensions,
  section,
  onSection,
  measureOn,
  onMeasure,
  onSnapshot,
  compareOn,
  onCompare,
  deviationOn,
  onDeviation,
  compareId,
  onCompareId,
  compareOptions,
  busy,
}: {
  partsOn: boolean;
  onParts: () => void;
  cubeOn: boolean;
  onCube: () => void;
  mode: ViewMode;
  onMode: (mode: ViewMode) => void;
  preset: CameraPreset;
  onPreset: (preset: CameraPreset) => void;
  explode: number;
  onExplode: (value: number) => void;
  turntable: boolean;
  onTurntable: () => void;
  dimensions: boolean;
  onDimensions: () => void;
  section: number | null;
  onSection: (position: number | null) => void;
  measureOn: boolean;
  onMeasure: () => void;
  onSnapshot: () => void;
  compareOn: boolean;
  onCompare: () => void;
  deviationOn: boolean;
  onDeviation: () => void;
  compareId: string | null;
  onCompareId: (id: string) => void;
  compareOptions: DesignSummary[];
  busy: boolean;
}) {
  const [exploding, setExploding] = useState(explode > 0);
  return (
    <div className="pointer-events-none flex flex-col items-center gap-2">
      <div className="pointer-events-auto flex flex-wrap justify-center gap-2 empty:hidden">
        {exploding && (
          <Amount
            label="Pull apart"
            value={explode}
            onChange={onExplode}
            shown={`${Math.round(explode * 100)}%`}
          />
        )}
        {section != null && (
          <Amount
            label="Cut at"
            value={section}
            onChange={onSection}
            shown={`${Math.round(section * 100)}%`}
          />
        )}
        {compareOn && (
          <div className="flex h-9 items-center gap-2 rounded-lg bg-popover/90 pr-1 pl-3 text-xs">
            <label htmlFor="compare-design">Compare with</label>
            <select
              id="compare-design"
              value={compareId ?? ""}
              onChange={(event) => onCompareId(event.target.value)}
              className="h-7 px-2 text-xs"
            >
              {compareOptions.map((design) => (
                <option key={design.design_id} value={design.design_id}>
                  {design.design_id}
                </option>
              ))}
            </select>
            <button
              type="button"
              aria-pressed={deviationOn}
              onClick={onDeviation}
              className="flex h-7 items-center gap-1.5 rounded-md px-2 text-text-2 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring aria-pressed:bg-primary aria-pressed:text-primary-foreground"
            >
              <Scan className="size-3.5" /> Show difference
            </button>
          </div>
        )}
      </div>
      <div
        role="toolbar"
        aria-label="Viewer tools"
        className="pointer-events-auto flex max-w-full items-center gap-1 overflow-x-auto rounded-xl bg-popover/90 p-1.5 shadow-float"
      >
        <Tool
          icon={ArrowsOutLineHorizontal}
          label="Pull apart"
          on={exploding}
          onClick={() => {
            onExplode(exploding ? 0 : 0.6);
            setExploding(!exploding);
          }}
        />
        <Tool
          icon={Scissors}
          label="Cut"
          on={section != null}
          onClick={() => onSection(section == null ? 0.5 : null)}
        />
        <Tool icon={Crosshair} label="Measure" on={measureOn} onClick={onMeasure} />
        <Tool icon={Ruler} label="Size" on={dimensions} onClick={onDimensions} />
        <Tool
          icon={GitDiff}
          label="Compare"
          on={compareOn}
          onClick={onCompare}
          disabled={compareOptions.length === 0}
          title={compareOptions.length === 0 ? "Import a second design to compare" : undefined}
        />
        <Divider />
        <Tool
          icon={Selection}
          label="Engineering look"
          on={mode === "engineering"}
          onClick={() => onMode(mode === "engineering" ? "studio" : "engineering")}
        />
        <Tool icon={ArrowClockwise} label="Turntable" on={turntable} onClick={onTurntable} />
        <Tool icon={ListBullets} label="Parts" on={partsOn} onClick={onParts} />
        <Tool icon={Cube} label="View cube" on={cubeOn} onClick={onCube} />
        <Divider />
        {CAMERA_PRESETS.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={preset === option.value}
            onClick={() => onPreset(option.value)}
            className="h-8 shrink-0 rounded-lg px-2.5 text-sm text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring aria-pressed:bg-accent aria-pressed:text-foreground"
          >
            {option.label}
          </button>
        ))}
        <Divider />
        <IconButton
          className="size-8"
          aria-label="Save picture"
          title="Save picture"
          onClick={onSnapshot}
          disabled={busy}
        >
          <Camera />
        </IconButton>
      </div>
    </div>
  );
}

const Divider = () => <span aria-hidden className="mx-1 h-5 w-px shrink-0 bg-border" />;

function Amount({
  label,
  value,
  shown,
  onChange,
}: {
  label: string;
  value: number;
  shown: string;
  onChange: (value: number) => void;
}) {
  return (
    <label className="flex h-9 items-center gap-3 rounded-lg bg-popover/90 px-3 text-xs">
      {label}
      <input
        type="range"
        min={0}
        max={1}
        step={0.01}
        value={value}
        onChange={(event) => onChange(event.target.valueAsNumber)}
        className="w-36"
      />
      <span className="tabular w-8 text-right text-text-2">{shown}</span>
    </label>
  );
}

function Tool({
  icon: Glyph,
  label,
  on,
  ...props
}: { icon: Icon; label: string; on: boolean } & React.ComponentProps<"button">) {
  return (
    <button
      type="button"
      aria-pressed={on}
      className="flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-sm text-text-2 transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-40 aria-pressed:bg-primary aria-pressed:text-primary-foreground"
      {...props}
    >
      <Glyph className="size-4" weight={on ? "fill" : "regular"} /> {label}
    </button>
  );
}
