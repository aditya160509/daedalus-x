import { z } from "zod";
import { request } from "./client";

// Analysis (T19 energy audit, T21 beam FEM)
const PlannerSd = z.object({ cda: z.number(), crr: z.number(), thrust: z.number() });

const PlannerStep = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("timing_run"),
    track_m: z.number(),
    mass_kg: z.number(),
    information_gain_nats: z.number(),
    relative_sd: PlannerSd,
    points_sd: z.number().nullish(),
  }),
  z.object({
    kind: z.literal("coast_down"),
    speed_mps: z.number(),
    distance_m: z.number(),
    mass_kg: z.number(),
    information_gain_nats: z.number(),
    relative_sd: PlannerSd,
    points_sd: z.number().nullish(),
  }),
]);

const TestPlan = z.object({
  starting_relative_sd: PlannerSd,
  starting_points_sd: z.number().nullish(),
  poorly_identified: z.array(z.string()),
  steps: z.array(PlannerStep),
  assumptions: z.array(z.string()),
});

type TestPlan = z.infer<typeof TestPlan>;

export interface TestPlanRequest {
  thrust: { t_s: number[]; force_n: number[] };
  cda_m2: number;
  crr: number;
  thrust_scale: number;
  rho_kg_m3: number;
  candidates: { track_m: number; mass_kg: number }[];
  coast_downs: { speed_mps: number; distance_m: number; mass_kg: number }[];
  sigma_s: number;
  prior_relative_sd: number;
  budget: number;
  points_target?: { track_m: number; mass_kg: number };
  points_per_ms?: number;
}

export const getTestPlan = (input: TestPlanRequest) =>
  request("/v1/analysis/test-plan", TestPlan, { method: "POST", body: JSON.stringify(input) });

const RacingOutcome = z.object({
  reaction_points_mean: z.number(),
  reaction_points_p05: z.number(),
  reaction_points_p95: z.number(),
  knockout_points_mean: z.number(),
  round_win_probabilities: z.array(z.number()),
  fastest_car_probability: z.number(),
  expected_bonus_points: z.number(),
  expected_total_points: z.number(),
  total_points_distribution: z.array(z.tuple([z.number(), z.number()])),
  field_source: z.enum(["measured", "estimated", "synthetic"]),
  performance_compliant: z.boolean(),
  assumptions: z.array(z.string()),
});

type RacingOutcome = z.infer<typeof RacingOutcome>;

export interface RacingPointsRequest {
  car_time_s: number[];
  reaction_mean_s: number;
  reaction_sd_s: number;
  /** Either the published field or all four explicit rival inputs, never both. */
  field?: "world_finals_2026";
  other_best_total_s?: number[];
  other_best_car_s?: number[];
  round_opponents_s?: number[][];
  field_source?: "measured" | "estimated" | "synthetic";
  reaction_races: number;
  dnf_probability: number;
  performance_compliant: boolean;
  seed: number;
}

export const racingPoints = (req: RacingPointsRequest) =>
  request("/v1/analysis/racing-points", RacingOutcome, {
    method: "POST",
    body: JSON.stringify(req),
  });

const PublishedField = z.object({
  event: z.string(),
  teams: z.number(),
  best_total_s: z.array(z.object({ rank: z.number(), time_s: z.number() })),
  best_car_s: z.array(z.object({ quantile: z.number(), time_s: z.number() })),
  source_url: z.url({ protocol: /^https$/ }),
  date_read: z.string(),
  caveat: z.string(),
});

export const getPublishedField = () => request("/v1/analysis/field", PublishedField);

const BeamMaterial = z.object({
  name: z.string(),
  youngs_modulus_gpa: z.number(),
  strength_mpa: z.number(),
  source: z.enum(["measured", "estimated"]),
  note: z.string(),
});

const BeamMaterials = z.object({
  materials: z.record(z.string(), BeamMaterial),
  rule_load_tests_kg: z.record(z.string(), z.number()),
});

export const getBeamMaterials = () => request("/v1/analysis/beam/materials", BeamMaterials);

const BeamResult = z.object({
  max_deflection_mm: z.number(),
  max_moment_nmm: z.number(),
  max_stress_mpa: z.number(),
  safety_factor: z.number().nullable(),
  moment_nmm: z.array(z.number()),
  stress_mpa: z.array(z.number()),
  strength_mpa: z.number(),
  material: z.string(),
  material_source: z.enum(["measured", "estimated"]),
  x_mm: z.array(z.number()),
  deflection_mm: z.array(z.number()),
});

export type BeamResult = z.infer<typeof BeamResult>;

export interface BeamRequest {
  length_m: number;
  section:
    | { kind: "rectangle"; width_m: number; depth_m: number }
    | { kind: "circle"; outer_m: number }
    | { kind: "tube"; outer_m: number; inner_m: number };
  material: string;
  supports: Record<string, "fixed" | "pinned">;
  point_loads_n: Record<string, number>;
}

export const solveBeam = (req: BeamRequest) =>
  request("/v1/analysis/beam", BeamResult, { method: "POST", body: JSON.stringify(req) });

const PairedTimingResult = z.object({
  provenance: z.literal("user_entered"),
  source_label: z.string(),
  pairing_basis: z.string(),
  pairs: z.number(),
  mean_difference_ms: z.number(),
  sd_difference_ms: z.number(),
  ci_ms: z.tuple([z.number(), z.number()]),
  p_two_sided: z.number(),
  alpha: z.number(),
  planned_pairs: z.number(),
  target_power: z.number(),
  minimum_detectable_ms: z.number(),
  meaningful_effect_ms: z.number().nullable(),
  required_pairs: z.number().int().nullable(),
  required_pairs_status: z.string(),
  power_at_required: z.number().nullable(),
  power_below_required: z.number().nullable(),
  rows: z.array(
    z.object({
      pair_id: z.string(),
      baseline_s: z.number(),
      candidate_s: z.number(),
      difference_ms: z.number(),
    }),
  ),
  assumptions: z.array(z.string()),
  source_artifact_id: z.string(),
  result_artifact_id: z.string(),
});

export type PairedTimingResult = z.infer<typeof PairedTimingResult>;

export interface PairedTimingRequest {
  csv_text: string;
  source_label: string;
  pairing_basis: string;
  alpha: number;
  target_power: number;
  planned_pairs: number;
  meaningful_effect_ms: number | null;
}

export const analyzePairedTimings = (body: PairedTimingRequest) =>
  request("/v1/analysis/paired", PairedTimingResult, {
    method: "POST",
    body: JSON.stringify(body),
  });
