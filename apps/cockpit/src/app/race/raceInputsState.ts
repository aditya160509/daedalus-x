import { type Provenance } from "@/lib/api/client";
import type { ThrustEstimate, ThrustTrace } from "@/lib/thrust";

/** Starting assumptions, all labelled "estimated". The same values as src/daedalus/nominal.py. */
export const DEFAULT_CAR = { massG: 80, trackM: 20, cdaCm2: 15.4, crr: 0.025, rho: 1.204 };
export const DEFAULT_ESTIMATE: ThrustEstimate = {
  peakN: 17.11,
  riseS: 0.02,
  decayTauS: 0.1,
  burnS: 0.45,
};

export type ThrustSource =
  | { kind: "estimate"; params: ThrustEstimate }
  | { kind: "file"; name: string; trace: ThrustTrace; provenance: Provenance };

export type CarParamsUi = {
  massG: number;
  trackM: number;
  cdaCm2: number;
  crr: number;
  rho: number;
  tetherN?: number;
};
