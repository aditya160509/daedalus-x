import { z } from "zod";
import { Provenance, request } from "./client";
import { Job } from "./jobs";
import { RuleCheck } from "./forge";

// ORACLE (T10)
const OracleVariable = z.object({
  name: z.string(),
  unit: z.string(),
  low: z.number(),
  high: z.number(),
});

export const OracleState = z.object({
  variables: z.array(OracleVariable),
  observations: z.array(
    z.object({ unit: z.array(z.number()), cda_m2: z.number(), provenance: Provenance }),
  ),
  best: z.object({ index: z.number(), cda_m2: z.number(), race_time_s: z.number() }),
  next: z.object({
    params: z.record(z.string(), z.number()),
    unit: z.array(z.number()),
    expected_improvement_m2: z.number(),
    shortest_length_scale_variable: z.string(),
    cda_m2: z.number(),
    cda_sd_m2: z.number(),
    race_time_s: z.number(),
  }),
  aero_map: z.object({
    x: z.string(),
    y: z.string(),
    axis: z.array(z.number()),
    cda_m2: z.array(z.array(z.number())),
    cda_sd_m2: z.array(z.array(z.number())).optional(),
  }),
  benchmark: z.object({ gp: z.array(z.number()), lhs: z.array(z.number()) }).nullable(),
  provenance: z.enum(["synthetic", "simulated"]),
});

export type OracleState = z.infer<typeof OracleState>;

const AcquisitionRow = z.object({
  id: z.string(),
  created_at: z.string(),
  action: z.enum(["proceed", "edit", "veto"]),
  reason: z.string(),
  provenance: z.enum(["predicted", "synthetic"]),
  unit: z.array(z.number()),
  edited_unit: z.array(z.number()).nullable(),
  campaign_observations: z.number(),
  ei_m2: z.number(),
});

export const listOracleAcquisitions = () =>
  request("/v1/oracle/acquisition", z.array(AcquisitionRow));

export const recordOracleAcquisition = (input: {
  action: "proceed" | "edit" | "veto";
  unit: number[];
  edited_unit?: number[];
  reason: string;
}) =>
  request("/v1/oracle/acquisition", z.object({ id: z.string() }), {
    method: "POST",
    body: JSON.stringify(input),
  });

export const listCandidateForecasts = () =>
  request("/v1/oracle/candidate-forecasts", z.array(z.string()));

export const getCandidateScore = (design: string, run: string) =>
  request(
    `/v1/oracle/candidate-score?design=${encodeURIComponent(design)}&run=${encodeURIComponent(run)}`,
    z.object({
      design: z.string(),
      run: z.string(),
      predicted_cda_m2: z.number(),
      sd_m2: z.number(),
      actual_cda_m2: z.number(),
      speed_m_s: z.number(),
      provenance: z.enum(["predicted", "synthetic"]),
    }),
  );

export const getOracleState = () => request("/v1/oracle/state", OracleState);

const OraclePareto = z.object({
  objectives: z.array(z.string()),
  points: z.array(
    z.object({
      params: z.record(z.string(), z.number()),
      cda_m2: z.number(),
      cda_sd_m2: z.number(),
      race_p50_s: z.number(),
      race_p90_s: z.number(),
      mass_g: z.number(),
      rule_margin_mm: z.number(),
    }),
  ),
  robust_index: z.number(),
  race_spread: z.record(z.string(), z.number()),
  provenance: z.literal("predicted"),
});

type OraclePareto = z.infer<typeof OraclePareto>;

export const getOraclePareto = () => request("/v1/oracle/pareto", OraclePareto);

const OracleGpDiagnostics = z.object({
  fit_success: z.boolean(),
  fit_message: z.string(),
  noise_sd_m2: z.number(),
  noise_source: z.literal("marginal_likelihood_fit_not_repeat_measurements"),
  repeat_inputs: z.number(),
  length_scales: z.array(
    z.object({
      name: z.string(),
      unit: z.string(),
      normalised: z.number(),
      physical: z.number(),
      at_bound: z.boolean(),
    }),
  ),
});

const OracleSensitivity = z.object({
  gp: OracleGpDiagnostics,
  method: z.enum(["sobol", "morris"]),
  samples: z.number(),
  seed: z.number(),
  input_distribution: z.string(),
  target: z.string(),
  confidence_level: z.number(),
  observations: z.number(),
  provenance: z.enum(["synthetic", "simulated"]),
  rows: z.array(
    z.object({
      name: z.string(),
      first_order: z.number().optional(),
      total_order: z.number().optional(),
      first_order_ci95: z.number().optional(),
      total_order_ci95: z.number().optional(),
      mu_star: z.number().optional(),
      sigma: z.number().optional(),
      mu_star_ci95: z.number().optional(),
    }),
  ),
});

export type OracleSensitivity = z.infer<typeof OracleSensitivity>;

export const getOracleSensitivity = (method: "sobol" | "morris") =>
  request(`/v1/oracle/sensitivity?method=${method}`, OracleSensitivity);

const OracleStudy = z.object({
  design_id: z.string(),
  artifact_id: z.string(),
  checks: z.array(RuleCheck),
  failed_rules: z.number().int(),
  manual_rules: z.number().int(),
  warnings: z.array(z.string()),
  provenance: z.literal("estimated"),
});

export const buildOracleStudy = (input: { baseline: string; unit: number[] }) =>
  request("/v1/oracle/build-next", OracleStudy, { method: "POST", body: JSON.stringify(input) });

export const OracleBenchmarkSpec = z.object({
  budget: z.number().int(),
  n_init: z.number().int(),
  seeds: z.number().int(),
  seed: z.number().int(),
});

export type OracleBenchmarkSpec = z.infer<typeof OracleBenchmarkSpec>;

const BenchmarkMethod = z.object({
  id: z.string(),
  label: z.string(),
  mean_cda_m2: z.array(z.number()),
  lower_cda_m2: z.array(z.number()),
  upper_cda_m2: z.array(z.number()),
  mean_regret_m2: z.array(z.number()),
  lower_regret_m2: z.array(z.number()),
  upper_regret_m2: z.array(z.number()),
});

export const OracleBenchmarkResult = z.object({
  provenance: z.literal("synthetic"),
  spec: OracleBenchmarkSpec,
  reference_cda_m2: z.number(),
  methods: z.array(BenchmarkMethod),
  evaluations: z.array(
    z.object({
      method: z.string(),
      seed: z.number().int(),
      index: z.number().int(),
      unit: z.array(z.number()),
      cda_m2: z.number(),
      reason: z.string(),
    }),
  ),
  assumptions: z.array(z.string()),
  job_id: z.string(),
  protocol_id: z.string(),
});

export type OracleBenchmarkResult = z.infer<typeof OracleBenchmarkResult>;

const OracleBenchmarkDetail = z.object({
  job: Job,
  protocol_id: z.string(),
  result_artifact_id: z.string().nullable(),
  protocol: z.object({
    spec: OracleBenchmarkSpec,
    objective: z.string(),
    budget_rule: z.string(),
    interval: z.string(),
    reference: z.string(),
    implementation: z.record(z.string(), z.string()),
  }),
  result: OracleBenchmarkResult.nullable(),
});

export const listOracleBenchmarks = () => request("/v1/oracle/benchmarks", z.array(Job));

export const getOracleBenchmark = (id: string) =>
  request(`/v1/oracle/benchmarks/${encodeURIComponent(id)}`, OracleBenchmarkDetail);

export const submitOracleBenchmark = (spec: OracleBenchmarkSpec) =>
  request("/v1/oracle/benchmarks", z.object({ job: Job, protocol_id: z.string() }), {
    method: "POST",
    body: JSON.stringify(spec),
  });

const OracleDiagnostics = z.object({
  provenance: z.enum(["synthetic", "simulated"]),
  observations: z.number().int(),
  mae_m2: z.number(),
  rmse_m2: z.number(),
  rows: z.array(
    z.object({
      index: z.number().int(),
      target_m2: z.number(),
      predicted_m2: z.number(),
      sd_m2: z.number(),
      lower90_m2: z.number(),
      upper90_m2: z.number(),
      error_m2: z.number(),
      provenance: Provenance,
    }),
  ),
  coverage: z.array(
    z.object({
      nominal: z.number(),
      observed: z.number(),
      count: z.number().int(),
      lower95: z.number(),
      upper95: z.number(),
    }),
  ),
  assumptions: z.array(z.string()),
});

export type OracleDiagnostics = z.infer<typeof OracleDiagnostics>;

export const getOracleDiagnostics = () => request("/v1/oracle/diagnostics", OracleDiagnostics);

const PointsPick = z.object({
  id: z.string(),
  params: z.record(z.string(), z.number()),
  unit: z.array(z.number()),
  mass_kg: z.number(),
  cda_mean_m2: z.number(),
  cda_sd_m2: z.number(),
  time_s: z.object({ p10: z.number(), p50: z.number(), p90: z.number() }),
  expected_points: z.number(),
  points_p10: z.number(),
  points_p90: z.number(),
  points_worst_tenth: z.number(),
  expected_penalty_points: z.number(),
});

export type PointsPick = z.infer<typeof PointsPick>;

const PointsPlan = z.object({
  fastest: PointsPick,
  safest: PointsPick,
  recommended: PointsPick,
  lowest_drag: PointsPick,
  decision: z.object({
    lowest_drag_id: z.string(),
    picked_id: z.string(),
    same_design: z.boolean(),
    points: z.number(),
    low95: z.number(),
    high95: z.number(),
    distinguishable: z.boolean(),
    summary: z.string(),
  }),
  candidates: z.number(),
  observations: z.object({ total: z.number(), synthetic: z.number() }),
  provenance: z.enum(["synthetic", "predicted"]),
  assumptions: z.array(z.string()),
});

export type PointsPlan = z.infer<typeof PointsPlan>;

/** Pick by expected racing points. Mass only varies between designs when a density is given. */
export const getPointsPlan = (bodyDensityKgM3: number | null) =>
  request("/v1/oracle/points", PointsPlan, {
    method: "POST",
    body: JSON.stringify({ body_density_kg_m3: bodyDensityKgM3 }),
  });
