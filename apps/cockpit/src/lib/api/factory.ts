import { z } from "zod";
import { request } from "./client";

const FactoryRow = z.object({
  design: z.string(),
  name: z.string(),
  knobs: z.record(z.string(), z.number()),
  legal: z.boolean(),
  mesh_ok: z.boolean(),
  problems: z.array(z.string()),
  acceptance: z.string(),
  cda_m2: z.number().nullable(),
  /** Share of the original car's drag area; negative is less drag. */
  change: z.number().nullable(),
  saves_ms: z.number().optional(),
  gains_points: z.number().optional(),
  verdict: z.string(),
});
export type FactoryRow = z.infer<typeof FactoryRow>;

const FactoryReport = z.object({
  provenance: z.literal("simulated"),
  baseline: z.string(),
  prefix: z.string(),
  baseline_cda_m2: z.number().nullable(),
  /** How much drag moves when only the mesh changes; smaller differences mean nothing. */
  mesh_noise: z.number().nullable(),
  variants: z.array(FactoryRow),
  ready: z.number(),
  go: z.boolean(),
});

const FactoryPlan = z.object({
  source: z.enum(["spread", "oracle"]),
  accepted_runs: z.number(),
  needed_runs: z.number(),
  command: z.string(),
});

export const getFactoryReport = () => request("/v1/factory/report", FactoryReport);

export const getFactoryPlan = (baseline: string, count: number) =>
  request(`/v1/factory/plan?baseline=${encodeURIComponent(baseline)}&count=${count}`, FactoryPlan);
