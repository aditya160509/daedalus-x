import { z } from "zod";
import { readF32, readU32, readU8 } from "@/lib/vizBinary";
import { ApiError, Provenance, request } from "./client";

const BufRef = z.object({
  offset: z.number().int().nonnegative(),
  length: z.number().int().nonnegative(),
  type: z.enum(["f32", "u32", "u8"]),
});
const Vec3 = z.tuple([z.number(), z.number(), z.number()]);

/** Layout and meaning of every field: `src/daedalus/pointsmap.py`. */
const PointsMapMeta = z.object({
  version: z.literal(1),
  design: z.string(),
  provenance: Provenance,
  /** Null until the strongest patches were moved and solved again. */
  check: z
    .object({
      state: z.enum(["pass", "fail"]),
      patches: z.array(
        z.object({
          group: z.string(),
          centre_m: Vec3,
          predicted_cd_per_mm: z.number(),
          measured_cd_per_mm: z.number().nullable(),
          scatter_cd_per_mm: z.number().nullable(),
          ratio: z.number().nullable(),
          result: z.string(),
        }),
      ),
    })
    .nullable(),
  arrays: z.object({
    positions: BufRef,
    indices: BufRef,
    points: BufRef,
    mask: BufRef,
    group: BufRef,
  }),
  groups: z.array(z.string()),
  /** `mask` values index this list; 0 is free to move. */
  reasons: z.array(z.string()),
  scale: z.object({
    step_mm: z.number(),
    patch_area_cm2: z.number(),
    cd_per_point: z.number(),
    ms_per_point: z.number(),
    /** Use ±range for a diverging colour scale centred on 0. */
    range: z.number(),
    free_share: z.number(),
  }),
  patches: z.array(
    z.object({
      group: z.string(),
      centre_m: Vec3,
      normal: Vec3,
      radius_m: z.number(),
      points: z.number(),
      predicted_cd_per_m: z.number(),
    }),
  ),
  baseline: z.object({
    cd: z.number(),
    cd_ci95: z.tuple([z.number(), z.number()]),
    cda_m2: z.number(),
    speed_m_s: z.number(),
    cells: z.number(),
    acceptance: z.string(),
    race_time_s: z.number().nullable(),
  }),
  assumptions: z.array(z.string()),
});
export type PointsMapMeta = z.infer<typeof PointsMapMeta>;

const path = (design: string) => `/v1/pointsmap/${encodeURIComponent(design)}`;

export const getPointsMap = (design: string) => request(path(design), PointsMapMeta);

/** @public For the 3D view. Views over the binary; `points` is signed, positive where pulling the surface out gains. */
export async function getPointsMapMesh(meta: PointsMapMeta) {
  const res = await fetch(`/api${path(meta.design)}/bin`);
  if (!res.ok) throw new ApiError(`Points map not readable (${res.status})`, res.status);
  const buffer = await res.arrayBuffer();
  const { positions, indices, points, mask, group } = meta.arrays;
  return {
    positions: readF32(buffer, positions),
    indices: readU32(buffer, indices),
    points: readF32(buffer, points),
    mask: readU8(buffer, mask),
    group: readU8(buffer, group),
  };
}
