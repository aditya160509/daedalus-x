import { z } from "zod";
import { Provenance, request } from "./client";

const Channel = z.object({
  name: z.string(),
  unit: z.string(),
  values: z.array(z.number()),
});

type Channel = z.infer<typeof Channel>;

export const RaceSimulation = z.object({
  model: z.string(),
  provenance: z.literal("predicted"),
  input_provenance: z.array(Provenance),
  finished: z.boolean(),
  time_s: z.number().nullable(),
  stop_reason: z.string(),
  peak_speed_m_s: z.number(),
  time_axis: Channel,
  channels: z.array(Channel),
});

export type RaceSimulation = z.infer<typeof RaceSimulation>;

export interface RaceSimulationRequest {
  model: "M1" | "M2";
  mass_kg: number;
  track_length_m: number;
  thrust: { t_s: number[]; force_n: number[]; provenance: Provenance; source: string };
  cda_m2: number;
  crr: number;
  rho_kg_m3: number;
  input_provenance: Provenance;
  tether_force_n?: number;
  rotating_mass_kg?: number;
}

export const simulateRace = (req: RaceSimulationRequest) =>
  request("/v1/race/simulate", RaceSimulation, { method: "POST", body: JSON.stringify(req) });

export const MonteCarlo = z.object({
  provenance: z.literal("predicted"),
  n: z.number(),
  seed: z.number(),
  finish_fraction: z.number(),
  mean_s: z.number().nullable(),
  std_s: z.number().nullable(),
  percentiles_s: z.record(z.string(), z.number()),
  sensitivity: z.record(z.string(), z.number()),
  histogram: z.object({ edges_s: z.array(z.number()), counts: z.array(z.number()) }),
  trajectory_band: z
    .object({
      time_s: z.array(z.number()),
      p5: z.array(z.number()),
      p50: z.array(z.number()),
      p95: z.array(z.number()),
    })
    .nullable(),
});

export type MonteCarlo = z.infer<typeof MonteCarlo>;

export interface UncertaintyInput {
  mass: number;
  cda: number;
  crr: number;
  thrust: number;
  cartridge_mass_half_range_g?: number;
  tether_force_scale_n?: number;
  expelled_gas_g?: number;
}

export const raceMonteCarlo = (
  race: RaceSimulationRequest,
  uncertainty: UncertaintyInput,
  n = 1000,
  seed = 0,
  trajectoryBand = false,
) =>
  request("/v1/race/montecarlo", MonteCarlo, {
    method: "POST",
    body: JSON.stringify({ race, uncertainty, n, seed, trajectory_band: trajectoryBand }),
  });

const NominalRace = z.object({
  race: z.object({
    mass_kg: z.number(),
    track_length_m: z.number(),
    thrust: z.object({
      t_s: z.array(z.number()),
      force_n: z.array(z.number()),
      source: z.string(),
    }),
    cda_m2: z.number(),
    crr: z.number(),
    tether_force_n: z.number(),
    rotating_mass_kg: z.number(),
    rho_kg_m3: z.number(),
  }),
  /** The shape behind the thrust curve, so it can be edited. */
  thrust_estimate: z
    .object({
      peak_n: z.number(),
      rise_s: z.number(),
      decay_tau_s: z.number(),
      burn_s: z.number(),
    })
    .optional(),
  time_s: z.number().nullable(),
  reaction_mean_s: z.number(),
  reaction_sd_s: z.number(),
  assumptions: z.array(z.string()),
});

export type NominalRace = z.infer<typeof NominalRace>;

/** The one set of default race inputs, shared with every server-side model. */
export const getNominalRace = () => request("/v1/race/nominal", NominalRace);

export interface WhatIfInput {
  mass_kg: number;
  cda_m2: number;
  crr: number;
  rotating_mass_kg: number;
  reaction_mean_s: number;
}

const WhatIfScore = z.object({
  time_s: z.number().nullable(),
  racing_points: z.number(),
  rule_penalty_points: z.number(),
  expected_points: z.number(),
});

const WhatIfResult = WhatIfScore.extend({
  delta_ms: z.number().nullable(),
  delta_points: z.number(),
  nominal: WhatIfScore,
  trust: z.object({ ok: z.boolean(), reasons: z.array(z.string()) }),
  assumptions: z.array(z.string()),
});

export const raceWhatIf = (input: WhatIfInput) =>
  request("/v1/race/what-if", WhatIfResult, { method: "POST", body: JSON.stringify(input) });

const Numbers = z.array(z.number());
const RunAnalysis = z.object({
  provenance: Provenance,
  s: Numbers,
  runs: z.array(
    z.object({
      name: z.string(),
      time_s: z.number(),
      t: Numbers,
      speed: Numbers,
      gap_ms: Numbers,
      accel_g: Numbers,
      thrust: Numbers,
      drag: Numbers,
      rolling: Numbers,
      power: Numbers,
      e_gas: Numbers,
      e_drag: Numbers,
      e_rolling: Numbers,
      e_car: Numbers,
      e_wheels: Numbers,
      phases: z.array(
        z.object({
          name: z.string(),
          from_m: z.number(),
          to_m: z.number(),
          ms: z.number(),
          km_h_change: z.number(),
          drag_mean_n: z.number(),
        }),
      ),
      energy: z.record(z.string(), z.number()),
      traps: z.array(z.object({ at_m: z.number(), km_h: z.number() })),
    }),
  ),
  mini_sectors: z.object({ edges: Numbers, owner: Numbers, ms: z.array(Numbers) }),
  force_value: z.object({ middle_m: Numbers, ms_per_metre: Numbers, force_n: z.number() }),
  exchange: z.array(z.object({ step: z.string(), ms: z.number() })),
  parts: z.array(z.object({ part: z.string(), share_pct: z.number(), ms: z.number() })),
  trade_off: z.object({
    mass_g: Numbers,
    cda_cm2: Numbers,
    ms: z.array(z.number().nullable()),
    versions: z.array(z.object({ name: z.string(), mass_g: z.number(), cda_cm2: z.number() })),
  }),
  duel: z.array(
    z.object({
      name: z.string(),
      faster_pct: z.number(),
      wins_pct: z.number(),
      gain_ms: z.number(),
      noise_ms: z.number(),
      runs_to_prove: z.number().nullable(),
      histogram: z.object({ edges_ms: Numbers, counts: Numbers }),
    }),
  ),
});
export type RunAnalysis = z.infer<typeof RunAnalysis>;

/** Versions of our car over the same 20 m; the first is what the others are read against. */
export const analyseRun = (
  versions: { name: string; race: RaceSimulationRequest }[],
  parts: Record<string, number>,
) =>
  request("/v1/race/run-analysis", RunAnalysis, {
    method: "POST",
    body: JSON.stringify({ versions, parts }),
  });
