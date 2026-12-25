import { BufferAttribute, BufferGeometry } from "three/webgpu";

/** Corners closer than this are one vertex. CAD exports split every face, so they must be welded. */
const WELD_M = 1e-5;

/**
 * Area-weighted normals that smooth across a surface but keep edges sharper than `crease` radians.
 * Same result as three's toCreasedNormals, with numeric keys: many times faster on a whole car.
 */
export function smoothNormals(source: BufferGeometry, crease: number): BufferGeometry {
  const flat = source.index ? source.toNonIndexed() : source;
  const p = flat.getAttribute("position").array;
  const corners = p.length / 3;
  const faces = corners / 3;
  const area = new Float32Array(faces * 3); // face normal scaled by twice the area
  const unit = new Float32Array(faces * 3);
  for (let f = 0; f < faces; f++) {
    const i = 9 * f;
    const ax = p[i + 3] - p[i];
    const ay = p[i + 4] - p[i + 1];
    const az = p[i + 5] - p[i + 2];
    const bx = p[i + 6] - p[i];
    const by = p[i + 7] - p[i + 1];
    const bz = p[i + 8] - p[i + 2];
    const n = [ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx];
    const size = Math.hypot(...n) || 1;
    for (let c = 0; c < 3; c++) {
      area[3 * f + c] = n[c];
      unit[3 * f + c] = n[c] / size;
    }
  }
  // Every corner points at the previous corner on the same welded vertex: linked lists, no arrays.
  const last = new Map<number, number>();
  const previous = new Int32Array(corners);
  const vertex = new Float64Array(corners);
  for (let c = 0; c < corners; c++) {
    const key =
      (Math.round(p[3 * c] / WELD_M) + 1e5) * 4e10 +
      (Math.round(p[3 * c + 1] / WELD_M) + 1e5) * 2e5 +
      (Math.round(p[3 * c + 2] / WELD_M) + 1e5);
    vertex[c] = key;
    previous[c] = last.get(key) ?? -1;
    last.set(key, c);
  }
  const limit = Math.cos(crease);
  const normals = new Float32Array(corners * 3);
  for (let c = 0; c < corners; c++) {
    const f = 3 * Math.floor(c / 3);
    let x = 0;
    let y = 0;
    let z = 0;
    for (let other = last.get(vertex[c]) ?? -1; other >= 0; other = previous[other]) {
      const g = 3 * Math.floor(other / 3);
      if (unit[f] * unit[g] + unit[f + 1] * unit[g + 1] + unit[f + 2] * unit[g + 2] < limit)
        continue;
      x += area[g];
      y += area[g + 1];
      z += area[g + 2];
    }
    const size = Math.hypot(x, y, z);
    normals[3 * c] = size ? x / size : unit[f];
    normals[3 * c + 1] = size ? y / size : unit[f + 1];
    normals[3 * c + 2] = size ? z / size : unit[f + 2];
  }
  flat.setAttribute("normal", new BufferAttribute(normals, 3));
  return flat;
}
