import { z } from "zod";
import { Provenance, request } from "./client";

const Interval = z.object({ value: z.number(), low95: z.number(), high95: z.number() });
export type Interval = z.infer<typeof Interval>;

const BlackBoxResult = z.object({
  provenance: Provenance,
  thrust_peak_n: Interval,
  thrust_impulse_n_s: Interval,
  cda_m2: Interval,
  friction_n: Interval,
  coast_resistance_n: Interval,
  coast_speed_m_s: z.number(),
  bias_g: Interval,
  /** 95 % half-width of the drag area, as a share of it. */
  drag_error: z.number(),
  drag_useful: z.boolean(),
  vibration_g: z.number(),
  vibration_needed_g: z.number().nullable(),
  clipped_s: z.number(),
  top_speed_m_s: z.number(),
  warnings: z.array(z.string()),
  assumptions: z.array(z.string()),
  thrust_curve: z.object({
    t_s: z.array(z.number()),
    force_n: z.array(z.number()),
    low95_n: z.array(z.number()),
    high95_n: z.array(z.number()),
  }),
  series: z.object({
    t_s: z.array(z.number()),
    measured_g: z.array(z.number()),
    fitted_g: z.array(z.number()),
    thrust_n: z.array(z.number()),
    drag_n: z.array(z.number()),
    friction_n: z.array(z.number()),
  }),
  /** The values a simulated run was made from; null for a real recording. */
  truth: z
    .object({
      thrust_peak_n: z.number(),
      thrust_impulse_n_s: z.number(),
      cda_m2: z.number(),
      friction_n: z.number(),
    })
    .nullable(),
  result_artifact_id: z.string().nullable(),
});
export type BlackBoxResult = z.infer<typeof BlackBoxResult>;

export type BlackBoxSetup = {
  mass_kg: number;
  sensor_range_g: number;
  gas_kg: number;
  burn_s: number;
  run_time_s: number | null;
};

export const separateRun = (csv: string, setup: BlackBoxSetup) =>
  request("/v1/blackbox/separate", BlackBoxResult, {
    method: "POST",
    body: JSON.stringify({ csv, setup }),
  });

export const simulateRun = (input: { vibration_g: number; sensor_range_g: number; seed: number }) =>
  request("/v1/blackbox/simulate", BlackBoxResult, {
    method: "POST",
    body: JSON.stringify(input),
  });
