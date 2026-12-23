import { z } from "zod";
import { request } from "./client";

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
