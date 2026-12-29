import { z } from "zod";
import { request } from "./client";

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
  U_m_s: z.number(),
  car: z.object({ length_m: z.number(), width_m: z.number(), height_m: z.number() }),
  acceptance: z.string(),
  reasons: z.array(z.string()),
  iterations: z.number().nullable(),
  bytes: z.number(),
  /** Only in the web copy: how the file is packed. See scene/tunnel/packed. */
  packed: z
    .array(
      BufRef.pick({ offset: true, type: true }).extend({
        at: z.number().int().nonnegative(),
        count: z.number().int().nonnegative(),
        stride: z.number().int().positive(),
        step: z.number().positive(),
      }),
    )
    .optional(),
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
  format: z.literal("float16-le"),
  components: z.tuple([
    z.literal("u_over_uinf"),
    z.literal("v_over_uinf"),
    z.literal("w_over_uinf"),
    z.literal("valid"),
  ]),
  order: z.string(),
  /** Where static Cp starts, counted in values. */
  cp_offset: z.number().int().positive(),
  dims: z.tuple([z.number(), z.number(), z.number()]),
  origin_m: z.tuple([z.number(), z.number(), z.number()]),
  spacing_m: z.tuple([z.number(), z.number(), z.number()]),
  bounds_m: z.array(z.number()).length(6),
  U_m_s: z.number().positive(),
  /** Only in the web copy: the file is packed in whole numbers of this step. */
  packed_step: z.number().positive().optional(),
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
