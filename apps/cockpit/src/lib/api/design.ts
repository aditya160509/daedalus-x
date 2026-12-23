import { z } from "zod";
import { Provenance, request } from "./client";
import { RuleCheck } from "./forge";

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

/** Real cars first: the first design is every page's default, and it must not be a generated study. */
export const listDesigns = async () =>
  (await request("/v1/designs", z.array(DesignSummary))).toSorted(
    (a, b) => +a.design_id.startsWith("oracle_") - +b.design_id.startsWith("oracle_"),
  );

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
