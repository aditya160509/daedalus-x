import { z } from "zod";
import { request } from "./client";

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

const EvidenceDecision = z.object({
  decision_id: z.string(),
  created_at: z.string(),
  candidate_ids: z.array(z.string()),
  accepted_id: z.string(),
  supporting_ids: z.array(z.string()),
  rationale: z.string(),
  reviewer: z.string(),
});

export const listEvidenceDecisions = () =>
  request("/v1/evidence/decisions", z.array(EvidenceDecision));

export const saveEvidenceDecision = (
  data: Omit<z.infer<typeof EvidenceDecision>, "decision_id" | "created_at">,
) =>
  request("/v1/evidence/decisions", EvidenceDecision, {
    method: "POST",
    body: JSON.stringify(data),
  });

export const listEvidence = (q?: string) =>
  request(`/v1/evidence/records${q ? `?q=${encodeURIComponent(q)}` : ""}`, z.array(EvidenceRow));
