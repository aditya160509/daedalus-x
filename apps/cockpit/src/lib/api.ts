import { z } from "zod";

/** Typed client for the Daedalus X API (proxied at /api by next.config.ts). */

export const Provenance = z.enum(["measured", "simulated", "predicted", "estimated", "synthetic"]);
export type Provenance = z.infer<typeof Provenance>;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail?: unknown,
  ) {
    super(message);
  }
}

async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    const headers = new Headers(init?.headers);
    if (!headers.has("content-type") && !(init?.body instanceof FormData)) {
      headers.set("content-type", "application/json");
    }
    res = await fetch(`/api${path}`, { ...init, headers });
  } catch {
    throw new ApiError("API unreachable — start it with `uv run daedalus-api`", 0);
  }
  const body: unknown = await res.json().catch(() => undefined);
  if (!res.ok) {
    throw new ApiError(formatDetail(body) ?? `Request failed (${res.status})`, res.status, body);
  }
  const parsed = schema.safeParse(body);
  if (!parsed.success) {
    throw new ApiError(`Response did not match contract: ${parsed.error.message}`, res.status);
  }
  return parsed.data;
}

function formatDetail(body: unknown): string | undefined {
  const detail =
    typeof body === "object" && body !== null && "detail" in body ? body.detail : undefined;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map(
        (d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`,
      )
      .join("; ");
  }
  return undefined;
}

const Health = z.object({ status: z.literal("ok") });
export const getHealth = () => request("/v1/health", Health);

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

export const DesignSummary = z.object({
  design_id: z.string(),
  source_file: z.string(),
  source_sha256: z.string(),
  length_m: z.number(),
  width_m: z.number(),
  height_m: z.number(),
  frontal_area_m2: z.number(),
  groups: z.record(z.string(), z.array(z.string())),
  warnings: z.array(z.string()),
  provenance: Provenance,
});
export type DesignSummary = z.infer<typeof DesignSummary>;
export const listDesigns = () => request("/v1/designs", z.array(DesignSummary));
export const designGlbUrl = (id: string) => `/api/v1/designs/${encodeURIComponent(id)}/display.glb`;

const DesignPart = z.object({
  label: z.string(),
  group: z.string(),
  volume_m3: z.number(),
  centroid_m: z.tuple([z.number(), z.number(), z.number()]).nullish(),
  bbox_min_m: z.tuple([z.number(), z.number(), z.number()]),
  bbox_max_m: z.tuple([z.number(), z.number(), z.number()]),
});
type DesignPart = z.infer<typeof DesignPart>;
export const DesignGeometry = z.object({
  design_id: z.string(),
  source_file: z.string(),
  source_sha256: z.string(),
  transform: z.record(z.string(), z.unknown()),
  length_m: z.number(),
  width_m: z.number(),
  height_m: z.number(),
  frontal_area_m2: z.number(),
  parts: z.array(DesignPart),
  groups: z.record(z.string(), z.array(z.string())),
  warnings: z.array(z.string()),
});
export type DesignGeometry = z.infer<typeof DesignGeometry>;
export const getDesignGeometry = (id: string) =>
  request(`/v1/designs/${encodeURIComponent(id)}/geometry.json`, DesignGeometry);

const RunState = z.enum(["running", "succeeded", "failed"]);
const CfdRunSummary = z.object({
  run_id: z.string(),
  state: RunState,
  speed_m_s: z.number(),
  cd: z.number().nullable(),
  acceptance: z.string().nullable(),
  has_viz: z.boolean().default(false),
});
type CfdRunSummary = z.infer<typeof CfdRunSummary>;
export const listCfdRuns = () => request("/v1/cfd/runs", z.array(CfdRunSummary));
const CfdWake = z.object({
  stations: z.array(
    z.object({
      x_over_L: z.number(),
      drag_n: z.number(),
      max_velocity_deficit: z.number(),
      wake_area_cm2: z.number(),
      valid_fraction: z.number(),
    }),
  ),
  loss_map: z.object({
    x_over_L: z.number(),
    y_mm: z.array(z.number()),
    z_mm: z.array(z.number()),
    cpt_loss: z.array(z.array(z.number().nullable())),
    velocity_deficit: z.array(z.array(z.number().nullable())),
  }),
  provenance: z.literal("simulated"),
});
const MeshDiagnostics = z.object({
  wall_y_plus: z.array(z.tuple([z.number(), z.number(), z.number(), z.number()])),
  quality: z
    .object({
      counts: z.array(z.number()),
      edges: z.array(z.number()),
      flagged_count: z.number(),
      cell_count: z.number(),
      bad_cells: z.array(z.tuple([z.number(), z.number(), z.number(), z.number()])),
    })
    .nullable(),
});
export const getMeshDiagnostics = (id: string, generate = false) =>
  request(`/v1/cfd/runs/${encodeURIComponent(id)}/mesh-diagnostics`, MeshDiagnostics, {
    method: generate ? "POST" : "GET",
  });
export const probeCfdCp = (id: string, start: number[], end: number[]) =>
  request(
    `/v1/cfd/runs/${encodeURIComponent(id)}/cp-probe`,
    z.object({ samples: z.array(z.tuple([z.number(), z.number().nullable()])) }),
    { method: "POST", body: JSON.stringify({ start_m: start, end_m: end }) },
  );

export const getCfdWake = (id: string) =>
  request(`/v1/cfd/runs/${encodeURIComponent(id)}/wake.json`, CfdWake);

const RENDER_VIEWS = ["iso", "side", "top", "front"] as const;
export type RenderView = (typeof RENDER_VIEWS)[number];
/** Server-rendered hero still (PNG, cached on disk after the first request). */
export const renderUrl = (runId: string, view: RenderView = "iso") =>
  `/api/v1/cfd/runs/${encodeURIComponent(runId)}/render?view=${view}`;

const Series = z.object({
  iteration: z.array(z.number()),
  values: z.record(z.string(), z.array(z.number())),
});
type Series = z.infer<typeof Series>;

const GroupForce = z.object({
  drag_x: z.number(),
  side_y: z.number(),
  lift_z: z.number(),
  pressure_drag_x: z.number(),
  viscous_drag_x: z.number(),
});

export const CfdResult = z.object({
  succeeded: z.boolean(),
  steps: z.array(
    z.object({
      name: z.string(),
      command: z.string(),
      seconds: z.number(),
      returncode: z.number(),
    }),
  ),
  cells: z.number().nullable(),
  mesh_ok: z.boolean().nullable(),
  mesh_failures: z.array(z.string()),
  iterations: z.number().nullable(),
  converged_by_residuals: z.boolean().nullable(),
  cd: z.number().nullable(),
  cl: z.number().nullable(),
  cd_window_spread: z.number().nullable(),
  cd_mean: z.number().nullable().optional(),
  cd_ci95: z.tuple([z.number(), z.number()]).nullable().optional(),
  acceptance_mode: z.enum(["steady", "averaged"]).optional(),
  forces_n: z.record(z.string(), GroupForce),
  force_sum_check: z.record(z.string(), z.number()),
  acceptance: z.string(),
  reasons: z.array(z.string()),
  host: z.record(z.string(), z.string()),
});
export type CfdResult = z.infer<typeof CfdResult>;

export const CfdRunDetail = z.object({
  run_id: z.string(),
  state: RunState,
  manifest: z.object({
    template: z.string(),
    config: z.record(z.string(), z.unknown()),
    car: z.object({
      length_m: z.number(),
      width_m: z.number(),
      height_m: z.number(),
      frontal_area_m2: z.number(),
      groups: z.array(z.string()),
    }),
    base_cells: z.array(z.number()),
    reference: z.object({
      U_m_s: z.number(),
      lRef_m: z.number(),
      Aref_full_m2: z.number(),
      Aref_half_m2: z.number(),
    }),
    assumptions: z.array(z.string()),
  }),
  result: CfdResult.nullable(),
  coefficients: Series.nullable(),
  residuals: Series.nullable(),
  provenance: z.literal("simulated"),
});
export type CfdRunDetail = z.infer<typeof CfdRunDetail>;
export const getCfdRun = (id: string) =>
  request(`/v1/cfd/runs/${encodeURIComponent(id)}`, CfdRunDetail);

const BufRef = z.object({
  offset: z.number().int().nonnegative(),
  length: z.number().int().nonnegative(),
  type: z.enum(["f32", "u32", "u8"]),
});
const MeshLayer = z.object({
  positions: BufRef,
  indices: BufRef,
  scalar: BufRef,
  group: BufRef.optional(),
  scalars: z.record(z.string(), BufRef).optional(),
  ranges: z.record(z.string(), z.tuple([z.number(), z.number()])).optional(),
  separation: BufRef.optional(),
  wall_traction: BufRef.optional(),
  vectors: BufRef.optional(),
  groups: z.array(z.string()).optional(),
  scalar_name: z.string(),
  range: z.tuple([z.number(), z.number()]),
});
const LineLayer = z.object({
  positions: BufRef,
  offsets: BufRef,
  scalar: BufRef,
  scalar_name: z.string(),
  range: z.tuple([z.number(), z.number()]),
});
export const VizMeta = z.object({
  version: z.union([z.literal(1), z.literal(2)]),
  diagnostics: z
    .object({
      wall_shear: z.enum(["available", "unavailable"]),
      missing_patches: z.array(z.string()).optional(),
      instruction: z.string().optional(),
      drag_check: z.boolean().nullable().optional(),
      drag_relative_error: z.number().nullable().optional(),
    })
    .optional(),
  adjoint: z
    .object({
      status: z.enum(["available", "unavailable"]),
      reason: z.string().optional(),
      field: z.string().optional(),
      assumptions: z.array(z.string()).optional(),
    })
    .nullable()
    .optional(),
  U_m_s: z.number(),
  car: z.object({ length_m: z.number(), width_m: z.number(), height_m: z.number() }),
  acceptance: z.string(),
  reasons: z.array(z.string()),
  iterations: z.number().nullable(),
  bytes: z.number(),
  layers: z.object({
    surface: MeshLayer,
    streamlines: LineLayer,
    wake: MeshLayer,
    centreline: MeshLayer,
    vortices: MeshLayer.extend({
      levels: z.array(z.number()),
      level_definition: z.string(),
    }).optional(),
    wake_shell: MeshLayer.extend({ definition: z.string() }).optional(),
    oilflow: LineLayer.optional(),
    sensitivity: MeshLayer.extend({
      scale_p99: z.number().nonnegative(),
      field: z.string(),
      provenance: z.literal("simulated"),
      assumptions: z.array(z.string()),
      sign: z.string(),
    }).optional(),
    separation: z
      .object({
        positions: BufRef,
        scalar: BufRef,
        scalar_name: z.string(),
        range: z.tuple([z.number(), z.number()]),
        definition: z.string(),
      })
      .optional(),
    xslices: MeshLayer.extend({ offsets: BufRef, x_m: z.array(z.number()) }).optional(),
  }),
  provenance: z.literal("simulated"),
  notes: z.array(z.string()),
});
export type VizMeta = z.infer<typeof VizMeta>;
type BufRef = z.infer<typeof BufRef>;

export const velocityMetaUrl = (runId: string) =>
  `/api/v1/cfd/runs/${encodeURIComponent(runId)}/vtk/velocity.json`;
export const velocityTextureUrl = (runId: string) =>
  `/api/v1/cfd/runs/${encodeURIComponent(runId)}/vtk/velocity.bin`;
export const vizMetaUrl = (runId: string) =>
  `/api/v1/cfd/runs/${encodeURIComponent(runId)}/viz.json`;
export const vizBinUrl = (runId: string) => `/api/v1/cfd/runs/${encodeURIComponent(runId)}/viz.bin`;

export const VelocityMeta = z.object({
  version: z.number(),
  format: z.literal("float32-le"),
  components: z.tuple([
    z.literal("u_over_uinf"),
    z.literal("v_over_uinf"),
    z.literal("w_over_uinf"),
    z.literal("valid"),
  ]),
  order: z.string(),
  dims: z.tuple([z.number(), z.number(), z.number()]),
  origin_m: z.tuple([z.number(), z.number(), z.number()]),
  spacing_m: z.tuple([z.number(), z.number(), z.number()]),
  bounds_m: z.array(z.number()).length(6),
  U_m_s: z.number().positive(),
  valid_fraction: z.number().min(0).max(1),
  speed_ratio_range: z.tuple([z.number(), z.number()]),
  bytes: z.number().int().nonnegative(),
  time: z.string(),
  source: z.string(),
  provenance: z.literal("simulated"),
});
export type VelocityMeta = z.infer<typeof VelocityMeta>;

export const DragBuildup = z.discriminatedUnion("wall_shear", [
  z.object({
    wall_shear: z.literal("unavailable"),
    missing_patches: z.array(z.string()),
    instruction: z.string(),
  }),
  z.object({
    wall_shear: z.literal("available"),
    x_m: z.array(z.number()),
    groups: z.record(z.string(), z.array(z.number())),
    total_cd: z.number(),
    reference_cd: z.number().nullable(),
    relative_error: z.number().nullable(),
    within_2_percent: z.boolean().nullable(),
    provenance: z.literal("simulated"),
    acceptance: z.string(),
    method: z.string(),
  }),
]);
export type DragBuildup = z.infer<typeof DragBuildup>;
export const getDragBuildup = (id: string) =>
  request(`/v1/cfd/runs/${encodeURIComponent(id)}/buildup.json`, DragBuildup);

const JobState = z.enum(["queued", "running", "succeeded", "failed", "cancelled"]);
export const Job = z.object({
  id: z.string(),
  kind: z.enum(["cfd_run", "cfd_viz", "geometry_import", "montecarlo_batch", "oracle_benchmark"]),
  params: z.record(z.string(), z.unknown()),
  state: JobState,
  created_at: z.string(),
  started_at: z.string().nullable(),
  finished_at: z.string().nullable(),
  pid: z.number().nullable(),
  log_path: z.string(),
  result_path: z.string().nullable(),
  error: z.string().nullable(),
});
export type Job = z.infer<typeof Job>;
export const listJobs = () => request("/v1/jobs", z.array(Job));
export const cancelJob = (id: string) =>
  request(`/v1/jobs/${encodeURIComponent(id)}/cancel`, Job, { method: "POST" });
const JobLog = z.object({
  text: z.string(),
  offset: z.number().int().nonnegative(),
  has_more: z.boolean(),
  stage_log: z.string(),
  iteration: z.number().nullable(),
  end_time: z.number().nullable(),
});
type JobLog = z.infer<typeof JobLog>;
export const getJobLog = (id: string, offset: number) =>
  request(`/v1/jobs/${encodeURIComponent(id)}/log?offset=${offset}`, JobLog);
export interface CfdJobInput {
  design: string;
  run: string;
  speed: number;
  fidelity: "quick" | "final";
  procs: number;
}
export const submitCfdJob = (params: CfdJobInput) =>
  request("/v1/jobs", Job, { method: "POST", body: JSON.stringify({ kind: "cfd_run", params }) });

const StudyCase = z.object({
  label: z.string(),
  run_id: z.string(),
  job_id: z.string(),
  base_cell_m: z.number(),
  speed_m_s: z.number(),
  cells: z.number().nullable(),
  cd: z.number().nullable(),
  reference_area_m2: z.number().positive().nullable().optional(),
  ci95: z.tuple([z.number(), z.number()]).nullable(),
  quality_eligible: z.boolean(),
  acceptance: z.string().nullable(),
});
export const GridStudy = z.object({
  study_id: z.string(),
  provenance: z.literal("simulated"),
  state: z.string(),
  note: z.string(),
  cases: z.array(StudyCase),
  gci: z
    .object({
      status: z.string(),
      reason: z.string(),
      ratio: z.number().nullable(),
      order: z.number().nullable(),
      extrapolated_cd: z.number().nullable(),
      gci_fine_pct: z.number().nullable(),
      asymptotic_ratio: z.number().nullable(),
    })
    .nullable(),
  speed_check: z
    .object({
      slope: z.number(),
      slope_ci95: z.tuple([z.number(), z.number()]),
      re_insensitive_within_ci: z.boolean(),
      interpretation: z.string(),
    })
    .nullable(),
});
export type GridStudy = z.infer<typeof GridStudy>;
export const listStudies = () => request("/v1/studies", z.array(GridStudy));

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
  provenance: z.enum(["synthetic", "mixed"]),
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
    }),
  ),
  robust_index: z.number(),
  race_spread: z.record(z.string(), z.number()),
  provenance: z.literal("predicted"),
});
type OraclePareto = z.infer<typeof OraclePareto>;
export const getOraclePareto = () => request("/v1/oracle/pareto", OraclePareto);

// Sealed predictions (T09)
const Qty = z.object({ value: z.number(), unit: z.string() });
const SealedPrediction = z.looseObject({
  prediction_id: z.string(),
  predicted: Qty,
  interval_low: Qty,
  interval_high: Qty,
  sealed_at: z.string().nullable(),
  manifest_hash: z.string().nullable(),
});
type SealedPrediction = z.infer<typeof SealedPrediction>;
export const listPredictions = () => request("/v1/predictions", z.array(SealedPrediction));
const AnchorVerificationRecord = z.object({
  verification_id: z.string(),
  created_at: z.string(),
  prediction_id: z.string(),
  token_artifact_id: z.string(),
  ca_artifact_id: z.string(),
  verified: z.boolean(),
  detail: z.string(),
  command: z.string(),
  openssl_version: z.string().nullable(),
  gen_time: z.string().nullable(),
});
type AnchorVerificationRecord = z.infer<typeof AnchorVerificationRecord>;
const AnchorStatus = z.object({
  token_count: z.number().int().nonnegative(),
  ca_configured: z.boolean(),
  verification_count: z.number().int().nonnegative(),
  latest_verification: AnchorVerificationRecord.nullable(),
});
const AnchorResponse = z.object({
  prediction_id: z.string(),
  tsa: z.string(),
  gen_time: z.string(),
  verify: z.string(),
});
const AnchorHistory = z.object({
  prediction_id: z.string(),
  tokens: z.array(
    z.object({
      artifact_id: z.string(),
      created_at: z.string(),
      content_sha256: z.string(),
    }),
  ),
  verifications: z.array(AnchorVerificationRecord),
});
export const getAnchorStatus = (id: string) =>
  request(`/v1/analysis/predictions/${encodeURIComponent(id)}/anchor`, AnchorStatus);
export const getAnchorHistory = (id: string) =>
  request(`/v1/analysis/predictions/${encodeURIComponent(id)}/anchor/history`, AnchorHistory);
export const submitAnchor = (id: string) =>
  request(`/v1/analysis/predictions/${encodeURIComponent(id)}/anchor`, AnchorResponse, {
    method: "POST",
  });
export const verifyAnchor = (id: string) =>
  request(
    `/v1/analysis/predictions/${encodeURIComponent(id)}/anchor/verify`,
    AnchorVerificationRecord,
    {
      method: "POST",
    },
  );
const ScoreResult = z.looseObject({ inside_interval: z.boolean() });
export const scorePrediction = (id: string, measured_s: number) =>
  request(`/v1/predictions/${id}/score`, ScoreResult, {
    method: "POST",
    body: JSON.stringify({ measured_value: measured_s, unit: "s" }),
  });

// FORGE (T11)
export const RuleCheck = z.object({
  rule_id: z.string(),
  name: z.string(),
  page: z.number(),
  unit: z.string(),
  value: z.number().nullable(),
  min: z.number().nullable(),
  max: z.number().nullable(),
  margin: z.number().nullable(),
  state: z.enum(["pass_cad_only", "at_risk", "fail_cad", "manual_review"]),
  penalty: z.string(),
  parts: z.array(z.string()),
  note: z.string(),
  axis: z.enum(["x", "y", "z"]).nullable().optional(),
});
export type RuleCheck = z.infer<typeof RuleCheck>;
const PointsAtRisk = z.object({
  failing_points: z.number(),
  at_risk_points: z.number(),
  failing_rules: z.array(z.string()),
  at_risk_rules: z.array(z.string()),
  manual_review_rules: z.number(),
  unquantified_rules: z.array(z.string()),
});
const ForgeChecks = z.object({
  revision: z.string(),
  rulebook: z.string().optional(),
  is_reference_only: z.boolean(),
  checks: z.array(RuleCheck),
  points_at_risk: PointsAtRisk.optional(),
});
export const getForgeChecks = (design: string) =>
  request(`/v1/forge/checks?design=${encodeURIComponent(design)}`, ForgeChecks);

export const getForgeFrontierSamples = (design: string) =>
  request(
    `/v1/forge/frontier-samples?design=${encodeURIComponent(design)}`,
    z.object({
      rows: z.array(
        z.object({
          design: z.string(),
          area_cm2: z.number(),
          margin_mm: z.number(),
          failed: z.number(),
          manual: z.number(),
          frontier: z.boolean(),
        }),
      ),
      rules: z.number(),
      excluded: z.number(),
      outside_sample_limit: z.number(),
    }),
  );
const ForgeFrontier = z.object({
  rows: z.array(
    z.object({
      rule_id: z.string(),
      name: z.string(),
      headroom: z.number(),
      unit: z.string(),
      points_if_one_unit_over: z.number().nullable(),
      limit_side: z.enum(["min", "max"]),
    }),
  ),
});
export type ForgeFrontier = z.infer<typeof ForgeFrontier>;
export const getForgeFrontier = (design: string) =>
  request(`/v1/forge/frontier?design=${encodeURIComponent(design)}`, ForgeFrontier);

export const measureForge = (design: string) =>
  request(
    `/v1/forge/measure?design=${encodeURIComponent(design)}`,
    z.object({ design: z.string(), parts_measured: z.number() }),
    { method: "POST" },
  );

const RuleRisk = z.object({
  rule_id: z.string(),
  name: z.string(),
  page: z.number().int().positive(),
  unit: z.string(),
  value: z.number(),
  min: z.number().nullable(),
  max: z.number().nullable(),
  margin: z.number().nullable(),
  sigma: z.number(),
  pass_probability: z.number(),
  expected_points_lost: z.number().nullable(),
  penalty: z.string(),
});
const ForgeRisk = z.object({
  design: z.string(),
  revision: z.string(),
  rulebook: z.string(),
  sigma_mm: z.number(),
  samples: z.number(),
  rules: z.array(RuleRisk),
  overall_pass_probability: z.number(),
  expected_points_lost: z.number(),
  p95_points_lost: z.number(),
  cvar95_points_lost: z.number(),
  excluded_rules: z.number(),
  unquantified_rules: z.array(z.string()),
  assumptions: z.array(z.string()),
});
export type ForgeRisk = z.infer<typeof ForgeRisk>;
export const getForgeRisk = (design: string, sigma_mm: number) =>
  request(`/v1/forge/pass-probability`, ForgeRisk, {
    method: "POST",
    body: JSON.stringify({ design, sigma_mm }),
  });

const RuleClass = z.enum(["general", "safety", "performance"]);
const ForgeClassRow = z.object({
  rule_id: z.string(),
  name: z.string(),
  page: z.number(),
  rule_class: RuleClass,
  state: z.enum(["pass_cad_only", "at_risk", "guard_band", "fail_cad", "manual_review"]),
  unit: z.string(),
  margin: z.number().nullable(),
  guard_band: z.number(),
  guarded_margin: z.number().nullable(),
  per: z.enum(["car", "wheel", "axle", "each"]),
  count: z.number(),
  count_is_minimum: z.boolean(),
  rectify: z.boolean(),
  points: z.number().nullable(),
  points_if_rectified: z.number().nullable(),
});
const ForgeClasses = z.object({
  design: z.string(),
  revision: z.string(),
  provenance: z.literal("estimated"),
  summary: z.object({
    cars: z.number(),
    guard_band: z.record(z.string(), z.number()),
    rows: z.array(ForgeClassRow),
    classes: z.array(
      z.object({
        rule_class: RuleClass,
        rules: z.number(),
        failing: z.number(),
        inside_guard_band: z.number(),
        at_risk: z.number(),
        manual_review: z.number(),
        failing_points: z.number(),
        failing_points_if_rectified: z.number(),
        exposed_points: z.number(),
      }),
    ),
    failing_points: z.number(),
    failing_points_if_rectified: z.number(),
    exposed_points: z.number(),
    allocation_points: z.number(),
    points_kept: z.number(),
    points_kept_if_rectified: z.number(),
    award_eligibility: z.enum(["ineligible", "no_cad_failure"]),
    performance_failures: z.array(z.string()),
    performance_rules_unverified: z.number(),
    knockout_round_one_only: z.boolean(),
    safety_failures: z.array(z.string()),
    rectifiable_failures: z.array(z.string()),
    unquantified_rules: z.array(z.string()),
    assumptions: z.array(z.string()),
  }),
  risk: z
    .object({
      sigma_mm: z.number(),
      car_legal_probability: z.number(),
      team_legal_probability: z.number(),
      car_performance_compliant_probability: z.number(),
      knockout_round_one_only_probability: z.number(),
      expected_points: z.number(),
      expected_points_if_rectified: z.number(),
      expected_points_by_class: z.record(z.string(), z.number()),
      excluded_rules: z.number(),
      assumptions: z.array(z.string()),
    })
    .nullable(),
});
export type ForgeClasses = z.infer<typeof ForgeClasses>;
export const getForgeClasses = (design: string, guardMm: number, sigmaMm: number, cars: number) =>
  request(
    `/v1/forge/classes?design=${encodeURIComponent(design)}&guard_mm=${guardMm}&sigma_mm=${sigmaMm}&cars=${cars}`,
    ForgeClasses,
  );

// ATLAS evidence (T12)
const CoverageGap = z.object({
  gap_id: z.string(),
  kind: z.enum([
    "solver_run",
    "observation",
    "physical_build",
    "race_run",
    "prediction",
    "held_out_runs",
    "timestamp",
    "inspection",
  ]),
  entity_id: z.string(),
  entity_kind: z.string(),
  action: z.string(),
  detail: z.string(),
  related_ids: z.array(z.string()),
});
type CoverageGap = z.infer<typeof CoverageGap>;
export const EvidenceRow = z.object({
  id: z.string(),
  kind: z.string(),
  created_at: z.string(),
  body: z.record(z.string(), z.unknown()),
  verified: z.boolean(),
  gaps: z.array(CoverageGap).default([]),
});
export type EvidenceRow = z.infer<typeof EvidenceRow>;
const EvidenceCoverage = z.object({
  items: z.array(CoverageGap),
  counts: z.record(z.string(), z.number()),
});
type EvidenceCoverage = z.infer<typeof EvidenceCoverage>;
export const getEvidenceCoverage = () => request("/v1/evidence/coverage", EvidenceCoverage);
const EvidenceLineage = z.object({
  nodes: z.array(EvidenceRow),
  edges: z.array(
    z.object({ id: z.string(), source: z.string(), target: z.string(), field: z.string() }),
  ),
  truncated: z.boolean(),
  outside_window: z.number(),
  missing_references: z.array(z.string()),
});
type EvidenceLineage = z.infer<typeof EvidenceLineage>;
export const getEvidenceLineage = () => request("/v1/evidence/lineage", EvidenceLineage);

export const listEvidence = (q?: string) =>
  request(`/v1/evidence/records${q ? `?q=${encodeURIComponent(q)}` : ""}`, z.array(EvidenceRow));

const CadImport = z.object({
  design_id: z.string(),
  artifact_id: z.string(),
  warnings: z.array(z.string()),
  checks: z.array(RuleCheck),
});
type CadImport = z.infer<typeof CadImport>;

/** Save the in-browser CAD's parts (one named STEP each) as a new, rule-checked car design. */
export const importCadStep = (parts: { name: string; blob: Blob }[], name: string) => {
  const body = new FormData();
  for (const p of parts) body.append("files", p.blob, `${p.name}.step`);
  body.append("name", name);
  return request("/v1/designs/import", CadImport, { method: "POST", body });
};

const RaceBreakdown = z.object({
  budget_ms: z.object({
    car_time_ms: z.number(),
    drag_ms: z.number(),
    rolling_ms: z.number(),
    mass_above_minimum_ms: z.number(),
    reaction_ms: z.number(),
    total_time_ms: z.number(),
  }),
  tornado: z.array(z.object({ input: z.string(), low_ms: z.number(), high_ms: z.number() })),
  exchange_rates: z.object({
    ms_per_gram: z.number(),
    ms_per_cm2_cda: z.number(),
    ms_per_0p001_crr: z.number(),
    ms_per_percent_thrust: z.number(),
  }),
});
export type RaceBreakdown = z.infer<typeof RaceBreakdown>;
export const getRaceSobol = (race: RaceSimulationRequest) =>
  request(
    "/v1/analysis/race-sobol",
    z.object({
      samples: z.number(),
      rows: z.array(
        z.object({
          name: z.string(),
          first_order: z.number(),
          total_order: z.number(),
          first_order_ci95: z.number(),
          total_order_ci95: z.number(),
        }),
      ),
    }),
    {
      method: "POST",
      body: JSON.stringify({
        mass_kg: race.mass_kg,
        track_length_m: race.track_length_m,
        thrust: { t_s: race.thrust.t_s, force_n: race.thrust.force_n },
        cda_m2: race.cda_m2,
        crr: race.crr,
        tether_force_n: race.tether_force_n,
        rho_kg_m3: race.rho_kg_m3,
      }),
    },
  );
export const getRaceBreakdown = (race: RaceSimulationRequest, reactionS: number) =>
  request("/v1/analysis/race-breakdown", RaceBreakdown, {
    method: "POST",
    body: JSON.stringify({
      mass_kg: race.mass_kg,
      track_length_m: race.track_length_m,
      thrust: { t_s: race.thrust.t_s, force_n: race.thrust.force_n },
      cda_m2: race.cda_m2,
      crr: race.crr,
      tether_force_n: race.tether_force_n,
      rho_kg_m3: race.rho_kg_m3,
      reaction_s: reactionS,
    }),
  });

// Analysis (T19 energy audit, T21 beam FEM)
const PlannerSd = z.object({ cda: z.number(), crr: z.number(), thrust: z.number() });
const PlannerStep = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("timing_run"),
    track_m: z.number(),
    mass_kg: z.number(),
    information_gain_nats: z.number(),
    relative_sd: PlannerSd,
  }),
  z.object({
    kind: z.literal("coast_down"),
    speed_mps: z.number(),
    distance_m: z.number(),
    mass_kg: z.number(),
    information_gain_nats: z.number(),
    relative_sd: PlannerSd,
  }),
]);
const TestPlan = z.object({
  starting_relative_sd: PlannerSd,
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
}
export const getTestPlan = (input: TestPlanRequest) =>
  request("/v1/analysis/test-plan", TestPlan, { method: "POST", body: JSON.stringify(input) });

export const EnergyAudit = z.object({
  thrust_work_j: z.number(),
  kinetic_energy_j: z.number(),
  losses_j: z.record(z.string(), z.number()),
  total_loss_j: z.number(),
  conversion_efficiency: z.number(),
  dominant_loss: z.string(),
  thrust_end_s: z.number(),
  kinetic_energy_at_thrust_end_j: z.number(),
  coast_phase_loss_j: z.number(),
  closure_error_j: z.number(),
  closure_fraction: z.number(),
  flows: z.array(z.object({ source: z.string(), target: z.string(), value_j: z.number() })),
});
export type EnergyAudit = z.infer<typeof EnergyAudit>;
export const getEnergyAudit = (race: RaceSimulationRequest) =>
  request("/v1/analysis/energy", EnergyAudit, {
    method: "POST",
    body: JSON.stringify({
      mass_kg: race.mass_kg,
      track_length_m: race.track_length_m,
      thrust: { t_s: race.thrust.t_s, force_n: race.thrust.force_n },
      cda_m2: race.cda_m2,
      crr: race.crr,
      tether_force_n: race.tether_force_n,
      rho_kg_m3: race.rho_kg_m3,
    }),
  });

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
  other_best_total_s: number[];
  other_best_car_s: number[];
  round_opponents_s: number[][];
  field_source: "measured" | "estimated" | "synthetic";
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

const TimingImport = z.object({
  filename: z.string(),
  units: z.record(z.string(), z.string()),
  warnings: z.array(z.string()),
  /** Zero-based positions of rows flagged by the backend median ± 5·MAD detector. */
  outlier_indices: z.array(z.number().int().nonnegative()).default([]),
  rows: z.array(
    z.object({
      run_no: z.number(),
      lane: z.string(),
      time_s: z.number(),
      reaction_s: z.number().nullable(),
      mass_kg: z.number().nullable(),
      notes: z.string(),
    }),
  ),
});
export type TimingImport = z.infer<typeof TimingImport>;
export const previewTimingImport = (file: File) => {
  const body = new FormData();
  body.append("file", file);
  return request("/v1/data/import?kind=race_timing", TimingImport, { method: "POST", body });
};
export const physicalReadingSubjects = () =>
  request("/v1/data/physical-readings/subjects", z.array(z.string()));
export const savePhysicalReading = (input: {
  subject_id: string;
  kind: string;
  reading: number;
  source: string;
}) =>
  request("/v1/data/physical-readings", z.object({ observation_id: z.string() }), {
    method: "POST",
    body: JSON.stringify(input),
  });
const BayesSummary = z.object({
  median: z.number(),
  p05: z.number(),
  p95: z.number(),
  information_gain: z.number().nullable(),
});
const BayesianCalibration = z.object({
  density_curves: z.record(z.string(), z.array(z.tuple([z.number(), z.number(), z.number()]))),
  summaries: z.record(z.string(), BayesSummary),
  effective_sample_size: z.number(),
  seed: z.number(),
  warnings: z.array(z.string()),
  held_out: z.array(
    z.object({
      measured_s: z.number(),
      median_s: z.number(),
      p05_s: z.number(),
      p95_s: z.number(),
      error_s: z.number(),
      predictive_rank: z.number().min(0).max(1).optional(),
    }),
  ),
  study_id: z.string(),
  model_id: z.string(),
});
interface CalibrationRun {
  time_s: number;
  track_m: number;
  sigma_s: number;
  mass_kg: number;
}
export interface BayesianCalibrationRequest {
  points: CalibrationRun[];
  held_out: CalibrationRun[];
  thrust_t_s: number[];
  thrust_force_n: number[];
  cda_m2: number;
  crr: number;
  thrust_scale: number;
  log_sd: number;
  extra_noise_scale_s: number;
  offset_sd_s: number;
  rho_kg_m3: number;
  seed: number;
  source_files?: { label: string; content_b64: string }[];
}
export const calibrateBayesian = (input: BayesianCalibrationRequest) =>
  request("/v1/calibrations/bayesian", BayesianCalibration, {
    method: "POST",
    body: JSON.stringify(input),
  });

const CalibrationStudySummary = z.object({
  study_id: z.string(),
  created_at: z.string(),
  method: z.string(),
  model_id: z.string(),
  n_runs: z.number().int().positive(),
  n_held_out: z.number().int().nonnegative(),
  source_labels: z.array(z.string()),
  medians: z.record(z.string(), z.number()).nullable(),
});
type CalibrationStudySummary = z.infer<typeof CalibrationStudySummary>;
export const applyRaceCalibration = (id: string, target: { mass_kg: number; track_m: number }) =>
  request(
    `/v1/calibration-studies/${encodeURIComponent(id)}/applications`,
    z.object({
      study_id: z.string(),
      model_id: z.string(),
      artifact_id: z.string(),
      cda_m2: z.number(),
      crr: z.number(),
      thrust_scale: z.number(),
      rho_kg_m3: z.number(),
      thrust_t_s: z.array(z.number()),
      thrust_force_n: z.array(z.number()),
    }),
    { method: "POST", body: JSON.stringify(target) },
  );
export type RaceCalibrationApplication = Awaited<ReturnType<typeof applyRaceCalibration>>;
const CalibrationStudyDetail = z.object({
  study: CalibrationStudySummary,
  inputs: z.object({
    points: z.array(
      z.object({
        time_s: z.number(),
        track_m: z.number(),
        sigma_s: z.number(),
        mass_kg: z.number(),
        reaction_s: z.number().nullable().optional(),
      }),
    ),
    held_out: z.array(
      z.object({
        time_s: z.number(),
        track_m: z.number(),
        sigma_s: z.number(),
        mass_kg: z.number(),
        reaction_s: z.number().nullable().optional(),
      }),
    ),
    thrust_t_s: z.array(z.number()),
    thrust_force_n: z.array(z.number()),
    cda_m2: z.number(),
    crr: z.number(),
    thrust_scale: z.number(),
    log_sd: z.number(),
    extra_noise_scale_s: z.number(),
    offset_sd_s: z.number(),
    rho_kg_m3: z.number(),
    seed: z.number(),
  }),
  results: z.looseObject({
    summaries: z.record(z.string(), BayesSummary).optional(),
    effective_sample_size: z.number().optional(),
    seed: z.number().optional(),
    warnings: z.array(z.string()).optional(),
    held_out: z.array(
      z.object({
        measured_s: z.number(),
        median_s: z.number(),
        p05_s: z.number(),
        p95_s: z.number(),
        error_s: z.number(),
        predictive_rank: z.number().min(0).max(1).optional(),
      }),
    ),
  }),
  sources: z.array(
    z.object({
      artifact_id: z.string(),
      label: z.string(),
      role: z.enum(["training", "held_out", "thrust", "other"]).nullable().optional(),
      content_sha256: z.string(),
      size_bytes: z.number().int().nonnegative(),
    }),
  ),
});
export type CalibrationStudyDetail = z.infer<typeof CalibrationStudyDetail>;
export const listCalibrationStudies = () =>
  request("/v1/calibration-studies", z.array(CalibrationStudySummary));
export const getCalibrationStudy = (id: string) =>
  request(`/v1/calibration-studies/${encodeURIComponent(id)}`, CalibrationStudyDetail);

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
  provenance: z.enum(["synthetic", "mixed"]),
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
  provenance: z.enum(["synthetic", "mixed"]),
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

const ArtifactVerification = z.object({
  artifact_id: z.string(),
  kind: z.string(),
  source_entity_id: z.string(),
  provenance: z.enum(["measured", "simulated", "predicted", "estimated", "synthetic"]),
  created_at: z.string(),
  expected_sha256: z.string(),
  actual_sha256: z.string().nullable(),
  size_bytes: z.number().nullable(),
  status: z.enum(["match", "mismatch", "missing"]),
});
type ArtifactVerification = z.infer<typeof ArtifactVerification>;
export const verifyArtifact = (id: string) =>
  request(`/v1/evidence/artifacts/${encodeURIComponent(id)}/verify`, ArtifactVerification);
