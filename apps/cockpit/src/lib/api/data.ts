import { z } from "zod";
import { request } from "./client";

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
