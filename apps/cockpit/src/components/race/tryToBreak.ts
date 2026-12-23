import type { CarParamsUi } from "@/app/race/raceInputsState";
import type { WhatIfInput } from "@/lib/api/race";

/** Slider values in the units a person reads. */
export interface Setup {
  massG: number;
  cdaCm2: number;
  crr: number;
  spinG: number;
  reactionMs: number;
}

/** Ranges reach past what the model is meant for on purpose: the panel has to say when it breaks. */
export const SLIDERS: {
  key: keyof Setup;
  label: string;
  unit: string;
  min: number;
  max: number;
  step: number;
  digits: number;
}[] = [
  { key: "massG", label: "Car mass", unit: "g", min: 40, max: 120, step: 0.5, digits: 1 },
  { key: "cdaCm2", label: "Drag area", unit: "cm²", min: 2, max: 60, step: 0.5, digits: 1 },
  { key: "crr", label: "Rolling resistance", unit: "", min: 0, max: 0.15, step: 0.001, digits: 3 },
  { key: "spinG", label: "Wheel spin mass", unit: "g", min: 0, max: 20, step: 0.1, digits: 1 },
  {
    key: "reactionMs",
    label: "Driver reaction",
    unit: "ms",
    min: 50,
    max: 600,
    step: 5,
    digits: 0,
  },
];

export const nominalSetup = (car: CarParamsUi, reactionMeanS: number): Setup => ({
  massG: car.massG,
  cdaCm2: car.cdaCm2,
  crr: car.crr,
  spinG: 0,
  reactionMs: Math.round(reactionMeanS * 1000),
});

export const toWhatIf = (setup: Setup): WhatIfInput => ({
  mass_kg: setup.massG / 1000,
  cda_m2: setup.cdaCm2 / 1e4,
  crr: setup.crr,
  rotating_mass_kg: setup.spinG / 1000,
  reaction_mean_s: setup.reactionMs / 1000,
});

/** Signed change in plain words; tiny changes are "no change", not "+0". */
export function change(value: number, digits: number, unit: string, more: string, less: string) {
  const size = Math.abs(value).toFixed(digits);
  if (Number(size) === 0) return "No change";
  return `${size} ${unit} ${value > 0 ? more : less}`;
}
