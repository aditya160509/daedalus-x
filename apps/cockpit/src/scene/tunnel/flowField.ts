import * as THREE from "three/webgpu";
import type { VelocityMeta } from "@/lib/api/viz";

export type Point = [number, number, number];

/** Solved air velocity on a uniform grid, in engineering metres (x downstream, y left, z up). */
export interface FlowField {
  /** u, v, w over free-stream speed, then 1 in air and 0 inside the car. */
  texture: THREE.Data3DTexture;
  /** Static pressure coefficient. */
  pressure: THREE.Data3DTexture;
  origin: Point;
  span: Point;
  /** Velocity over free-stream speed at a point; plain free stream outside the solved box. */
  sample: (x: number, y: number, z: number) => { u: number; v: number; w: number; valid: number };
  /** Static Cp at the nearest grid point; 0 outside the solved box. */
  cp: (x: number, y: number, z: number) => number;
}

function volume(data: Uint16Array, dims: readonly number[], format: THREE.PixelFormat) {
  const texture = new THREE.Data3DTexture(data, dims[0], dims[1], dims[2]);
  texture.format = format;
  texture.type = THREE.HalfFloatType;
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.unpackAlignment = 1;
  texture.needsUpdate = true;
  return texture;
}

export function flowField(meta: VelocityMeta, data: ArrayBuffer): FlowField {
  const [nx, ny, nz] = meta.dims;
  const all = new Uint16Array(data);
  const points = nx * ny * nz;
  if (all.length !== points * 5)
    throw new Error(`flow field has ${all.length} values, expected ${points * 5}`);
  const half = all.subarray(0, points * 4);
  const cpHalf = all.subarray(points * 4);
  const texture = volume(half, meta.dims, THREE.RGBAFormat);
  const pressure = volume(cpHalf, meta.dims, THREE.RedFormat);

  const values = Float32Array.from(half, (value) => THREE.DataUtils.fromHalfFloat(value));
  const [ox, oy, oz] = meta.origin_m;
  const [sx, sy, sz] = meta.spacing_m;
  const span: Point = [sx * (nx - 1), sy * (ny - 1), sz * (nz - 1)];

  const sample: FlowField["sample"] = (x, y, z) => {
    const gx = (x - ox) / sx;
    const gy = (y - oy) / sy;
    const gz = (z - oz) / sz;
    if (gx < 0 || gy < 0 || gz < 0 || gx > nx - 1 || gy > ny - 1 || gz > nz - 1)
      return { u: 1, v: 0, w: 0, valid: 1 };
    const ix = Math.min(nx - 2, Math.floor(gx));
    const iy = Math.min(ny - 2, Math.floor(gy));
    const iz = Math.min(nz - 2, Math.floor(gz));
    const out = [0, 0, 0, 0];
    for (let corner = 0; corner < 8; corner++) {
      const cx = corner & 1;
      const cy = (corner >> 1) & 1;
      const cz = corner >> 2;
      const weight =
        (cx ? gx - ix : 1 - gx + ix) * (cy ? gy - iy : 1 - gy + iy) * (cz ? gz - iz : 1 - gz + iz);
      const at = 4 * (ix + cx + nx * (iy + cy + ny * (iz + cz)));
      for (let c = 0; c < 4; c++) out[c] += weight * values[at + c];
    }
    return { u: out[0], v: out[1], w: out[2], valid: out[3] };
  };
  const cp: FlowField["cp"] = (x, y, z) => {
    const g = [Math.round((x - ox) / sx), Math.round((y - oy) / sy), Math.round((z - oz) / sz)];
    if (g.some((v, i) => v < 0 || v >= meta.dims[i])) return 0;
    return THREE.DataUtils.fromHalfFloat(cpHalf[g[0] + nx * (g[1] + ny * g[2])]);
  };
  return { texture, pressure, origin: [ox, oy, oz], span, sample, cp };
}

export interface Streamline {
  points: Point[];
  /** Travel time from the seed in units of metres over free-stream speed. */
  time: number[];
  speed: number[];
}

/** Midpoint-rule streamline from a seed, stopped at a wall, at `endX` or when the air stands still. */
export function traceStreamline(
  field: FlowField,
  seed: Point,
  endX: number,
  step = 0.003,
): Streamline {
  const line: Streamline = { points: [], time: [], speed: [] };
  let [x, y, z] = seed;
  let time = 0;
  for (let i = 0; i < 900 && x < endX; i++) {
    const a = field.sample(x, y, z);
    const speed = Math.hypot(a.u, a.v, a.w);
    if (a.valid < 0.5 || speed < 0.03) break;
    line.points.push([x, y, z]);
    line.time.push(time);
    line.speed.push(speed);
    const h = step / speed;
    const b = field.sample(x + (a.u * h) / 2, y + (a.v * h) / 2, z + (a.w * h) / 2);
    x += b.u * h;
    y += b.v * h;
    z = Math.max(0.0005, z + b.w * h);
    time += h;
  }
  return line;
}
