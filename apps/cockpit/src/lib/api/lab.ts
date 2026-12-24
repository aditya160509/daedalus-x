import { z } from "zod";
import { request } from "./client";

const Field = z.object({
  name: z.string(),
  label: z.string(),
  kind: z.enum(["number", "slider", "text", "select", "csv", "design"]),
  default: z.union([z.number(), z.string()]),
  unit: z.string(),
  min: z.number().nullable(),
  max: z.number().nullable(),
  options: z.array(z.string()),
  columns: z.array(z.string()),
  help: z.string(),
});
export type LabField = z.infer<typeof Field>;

const Tool = z.object({
  id: z.string(),
  group: z.string(),
  title: z.string(),
  about: z.string(),
  fields: z.array(Field),
});
export type LabTool = z.infer<typeof Tool>;

const Report = z.object({
  empty: z.string().nullable(),
  provenance: z.enum(["measured", "simulated", "predicted", "estimated", "synthetic"]),
  stats: z.array(
    z.object({
      label: z.string(),
      value: z.string(),
      unit: z.string(),
      proof: z.string(),
      tone: z.string(),
    }),
  ),
  tables: z.array(
    z.object({
      title: z.string(),
      columns: z.array(z.string()),
      rows: z.array(z.array(z.string())),
    }),
  ),
  charts: z.array(
    z.object({
      title: z.string(),
      x: z.string(),
      y: z.string(),
      series: z.array(
        z.object({
          name: z.string(),
          type: z.string(),
          points: z.array(z.array(z.number())),
        }),
      ),
    }),
  ),
  notes: z.array(z.string()),
  build_unit: z.array(z.number()).nullable(),
});
export type LabReport = z.infer<typeof Report>;
export type LabInputs = Record<string, number | string>;

export const listTools = () => request("/v1/lab", z.array(Tool));

export const savedInputs = (id: string) =>
  request(`/v1/lab/${id}/saved`, z.record(z.string(), z.union([z.number(), z.string()])));

export const runTool = (id: string, inputs: LabInputs, save: boolean) =>
  request(`/v1/lab/${id}`, Report, { method: "POST", body: JSON.stringify({ inputs, save }) });
