import { DataUtils } from "three/webgpu";
import type { VelocityMeta, VizMeta } from "@/lib/api/viz";

/**
 * The web copy packs its airflow (scripts/site.py): whole numbers of a small step, each stored as
 * the change from the one before, with the bytes sorted by weight so that they compress well.
 */
const signed = (value: number) => (value >>> 1) ^ -(value & 1);

/** The bytes of viz.bin again, at the places its layers point to. */
export function unpackSkin(viz: VizMeta, file: ArrayBuffer): ArrayBuffer {
  if (!viz.packed) return file;
  const bytes = new Uint8Array(file);
  const out = new ArrayBuffer(viz.bytes);
  for (const part of viz.packed) {
    const { at, offset, count, stride, step } = part;
    if (part.type === "u8") {
      new Uint8Array(out, offset, count).set(bytes.subarray(at, at + count));
      continue;
    }
    const values = part.type === "f32" ? new Float32Array(out, offset, count) : null;
    const whole = values ? null : new Uint32Array(out, offset, count);
    const last = new Int32Array(stride);
    for (let i = 0; i < count; i++) {
      const k = at + i;
      const packed =
        bytes[k] |
        (bytes[k + count] << 8) |
        (bytes[k + 2 * count] << 16) |
        (bytes[k + 3 * count] << 24);
      const value = (last[i % stride] += signed(packed));
      if (values) values[i] = value * step;
      else if (whole) whole[i] = value;
    }
  }
  return out;
}

/** The bytes of velocity.bin again: four half floats a point, then one static Cp a point. */
export function unpackAir(meta: VelocityMeta, file: ArrayBuffer): ArrayBuffer {
  const step = meta.packed_step;
  if (!step) return file;
  const bytes = new Uint8Array(file);
  const row = meta.dims[0];
  const points = row * meta.dims[1] * meta.dims[2];
  const out = new Uint16Array(points * 5);
  const halves = new Map<number, number>();
  for (let channel = 0; channel < 5; channel++) {
    const low = channel * 2 * points;
    let value = 0;
    for (let i = 0; i < points; i++) {
      if (i % row === 0) value = 0;
      value = ((value + signed(bytes[low + i] | (bytes[low + points + i] << 8))) << 16) >> 16;
      let half = halves.get(value);
      if (half === undefined) {
        half = DataUtils.toHalfFloat(value * step);
        halves.set(value, half);
      }
      out[channel < 4 ? 4 * i + channel : 4 * points + i] = half;
    }
  }
  return out.buffer;
}
