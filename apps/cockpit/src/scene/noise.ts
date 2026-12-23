import * as THREE from "three/webgpu";

const SIZE = 32;
let shared: THREE.Data3DTexture | null = null;

/** Tiling noise as SIZE³ numbers: random lattice values, smoothly interpolated, two octaves. */
function tilingNoise(seed: number): Float32Array {
  let state = seed;
  const random = () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 2 ** 31 - 1;
  };
  const out = new Float32Array(SIZE ** 3);
  for (const [cells, gain] of [
    [6, 1],
    [12, 0.45],
  ]) {
    const lattice = Float32Array.from({ length: cells ** 3 }, random);
    const at = (x: number, y: number, z: number) =>
      lattice[(x % cells) + cells * ((y % cells) + cells * (z % cells))];
    for (let i = 0; i < out.length; i++) {
      const g = [i % SIZE, Math.floor(i / SIZE) % SIZE, Math.floor(i / SIZE ** 2)].map(
        (c) => (c * cells) / SIZE,
      );
      const base = g.map(Math.floor);
      const f = g.map((c, k) => (c - base[k]) ** 2 * (3 - 2 * (c - base[k])));
      let value = 0;
      for (let k = 0; k < 8; k++) {
        const o = [k & 1, (k >> 1) & 1, k >> 2];
        const weight = o.reduce((w, bit, axis) => w * (bit ? f[axis] : 1 - f[axis]), 1);
        value += weight * at(base[0] + o[0], base[1] + o[1], base[2] + o[2]);
      }
      out[i] += value * gain;
    }
  }
  return out;
}

/**
 * A small repeating texture shared by every scene. RGB is swirl without sources or sinks (the curl
 * of noise, unit RMS), alpha is plain noise in 0..1. One lookup replaces hundreds of shader
 * instructions, and the shaders compile many times faster.
 */
export function noiseTexture(): THREE.Data3DTexture {
  if (shared) return shared;
  const [a, b, c] = [tilingNoise(11), tilingNoise(23), tilingNoise(47)];
  const index = (x: number, y: number, z: number) =>
    ((x + SIZE) % SIZE) + SIZE * (((y + SIZE) % SIZE) + SIZE * ((z + SIZE) % SIZE));
  const curl = new Float32Array(SIZE ** 3 * 3);
  let sum = 0;
  for (let z = 0; z < SIZE; z++)
    for (let y = 0; y < SIZE; y++)
      for (let x = 0; x < SIZE; x++) {
        const d = (f: Float32Array, axis: 0 | 1 | 2) =>
          f[index(x + +(axis === 0), y + +(axis === 1), z + +(axis === 2))] -
          f[index(x - +(axis === 0), y - +(axis === 1), z - +(axis === 2))];
        const i = 3 * index(x, y, z);
        curl[i] = d(c, 1) - d(b, 2);
        curl[i + 1] = d(a, 2) - d(c, 0);
        curl[i + 2] = d(b, 0) - d(a, 1);
        sum += curl[i] ** 2 + curl[i + 1] ** 2 + curl[i + 2] ** 2;
      }
  const rms = Math.sqrt(sum / curl.length);
  const data = new Uint16Array(SIZE ** 3 * 4);
  for (let i = 0; i < SIZE ** 3; i++) {
    for (let k = 0; k < 3; k++)
      data[4 * i + k] = THREE.DataUtils.toHalfFloat(curl[3 * i + k] / rms);
    data[4 * i + 3] = THREE.DataUtils.toHalfFloat(Math.min(1, Math.max(0, a[i] * 0.55 + 0.5)));
  }
  shared = new THREE.Data3DTexture(data, SIZE, SIZE, SIZE);
  shared.format = THREE.RGBAFormat;
  shared.type = THREE.HalfFloatType;
  shared.minFilter = shared.magFilter = THREE.LinearFilter;
  shared.wrapS = shared.wrapT = shared.wrapR = THREE.RepeatWrapping;
  shared.needsUpdate = true;
  return shared;
}
