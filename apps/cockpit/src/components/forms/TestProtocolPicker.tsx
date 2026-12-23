"use client";

import { SegmentedControl } from "@/components/ui/primitives";

export const TEST_PROTOCOLS = {
  lab: { trackM: 10, alternativeTrackM: 5, timingSdMs: 1, budget: 4, coastDown: true },
  track: { trackM: 20, alternativeTrackM: 10, timingSdMs: 5, budget: 3, coastDown: false },
} as const;
export type TestProtocolId = keyof typeof TEST_PROTOCOLS | "custom";

const OPTIONS = [
  { value: "lab", label: "Lab day" },
  { value: "track", label: "Track day" },
  { value: "custom", label: "Custom" },
] as const;

export function TestProtocolPicker({
  value,
  onChange,
}: {
  value: TestProtocolId;
  onChange: (value: TestProtocolId) => void;
}) {
  return (
    <div className="space-y-2">
      <SegmentedControl
        options={OPTIONS}
        value={value}
        onChange={onChange}
        label="Kind of test day"
      />
      <p className="text-xs text-text-3">
        {value === "custom"
          ? "Your own settings"
          : `${TEST_PROTOCOLS[value].trackM} m track, timing good to ${TEST_PROTOCOLS[value].timingSdMs} ms (assumed)`}
      </p>
    </div>
  );
}
