import { z } from "zod";
import type { Season } from "@/lib/season";
import { request } from "./client";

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

const PhysicalBuildEntry = z.object({
  build_id: z.string(),
  build_batch: z.string(),
  manufacturing_route: z.string(),
});

const InspectionEntry = z.object({
  inspection_id: z.string(),
  build_id: z.string().nullable(),
  physical_part: z.string().nullish(),
  rule_id: z.string().nullable(),
  rule_clause: z.string().nullish(),
  rule_revision: z.string().nullish(),
  rulebook: z.string().nullish(),
  operator: z.string(),
  instrument: z.string().nullable(),
  created_at: z.string(),
  verdict: z.string(),
  raw_readings: z.array(z.object({ value: z.number(), unit: z.string() })),
});

export const listForgeBuilds = (design: string) =>
  request(
    `/v1/forge/physical-builds?design=${encodeURIComponent(design)}`,
    z.array(PhysicalBuildEntry),
  );

export const registerForgeBuild = (design: string, data: { batch: string; route: string }) =>
  request(`/v1/forge/physical-builds?design=${encodeURIComponent(design)}`, PhysicalBuildEntry, {
    method: "POST",
    body: JSON.stringify(data),
  });

export const listForgeInspections = (design: string) =>
  request(`/v1/forge/inspections?design=${encodeURIComponent(design)}`, z.array(InspectionEntry));

export const recordForgeInspection = (
  design: string,
  data: {
    build_id: string;
    rule_id: string;
    physical_part: string;
    operator: string;
    instrument: string;
    unit: string;
    readings: number[];
    verdict: "pass_measured" | "fail_measured" | "manual_review";
  },
) =>
  request(`/v1/forge/inspections?design=${encodeURIComponent(design)}`, InspectionEntry, {
    method: "POST",
    body: JSON.stringify(data),
  });

export const getForgeChecks = (design: string, season: Season) =>
  request(`/v1/forge/checks?design=${encodeURIComponent(design)}&rulebook=${season}`, ForgeChecks);

const RuleChanges = z.object({
  season: z.string(),
  since: z.string(),
  rows: z.array(
    z.object({ rule_id: z.string(), old: RuleCheck.nullable(), new: RuleCheck.nullable() }),
  ),
});

/** What a season changed since the India 2025-26 rulebook, with this car checked against both. */
export const getRuleChanges = (design: string, season: Season) =>
  request(`/v1/forge/changes?design=${encodeURIComponent(design)}&season=${season}`, RuleChanges);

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

export const getForgeFrontier = (design: string, season: Season) =>
  request(
    `/v1/forge/frontier?design=${encodeURIComponent(design)}&rulebook=${season}`,
    ForgeFrontier,
  );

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

export const getForgeRisk = (design: string, season: Season, sigma_mm: number) =>
  request(`/v1/forge/pass-probability`, ForgeRisk, {
    method: "POST",
    body: JSON.stringify({ design, rulebook: season, sigma_mm }),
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
export const getForgeClasses = (
  design: string,
  season: Season,
  guardMm: number,
  sigmaMm: number,
  cars: number,
) =>
  request(
    `/v1/forge/classes?design=${encodeURIComponent(design)}&rulebook=${season}&guard_mm=${guardMm}&sigma_mm=${sigmaMm}&cars=${cars}`,
    ForgeClasses,
  );
