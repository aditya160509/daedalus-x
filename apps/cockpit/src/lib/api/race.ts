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
