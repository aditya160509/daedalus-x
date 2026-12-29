import { DataUtils } from "three/webgpu";
import { expect, test } from "vitest";
import type { VelocityMeta, VizMeta } from "@/lib/api/viz";
import { unpackAir, unpackSkin } from "./packed";

/** The same packing as scripts/site.py: changes, zigzag, then the bytes by weight. */
function pack(values: number[], stride: number, width: number): number[] {
  const zigzag = values.map((value, i) => {
    const change = value - (i < stride ? 0 : values[i - stride]);
    return ((change << 1) ^ (change >> 31)) >>> 0;
  });
  return Array.from({ length: width }, (_, byte) =>
    zigzag.map((value) => (value >>> (8 * byte)) & 255),
  ).flat();
}

test("car skin comes back at the places its layers point to", () => {
  const points = [-1, 70_000, 3, 4, -5, 6];
  const faces = [0, 2, 1];
  const file = new Uint8Array([...pack(points, 3, 4), ...pack(faces, 1, 4), 7, 9]);
  const packed = [
    { at: 0, offset: 0, count: 6, stride: 3, step: 0.5, type: "f32" },
    { at: 24, offset: 24, count: 3, stride: 1, step: 1, type: "u32" },
    { at: 36, offset: 36, count: 2, stride: 1, step: 1, type: "u8" },
  ];
  const out = unpackSkin({ bytes: 40, packed } as unknown as VizMeta, file.buffer);
  expect([...new Float32Array(out, 0, 6)]).toEqual(points.map((value) => value / 2));
  expect([...new Uint32Array(out, 24, 3)]).toEqual(faces);
  expect([...new Uint8Array(out, 36, 2)]).toEqual([7, 9]);
});

test("air comes back as half floats, each row starting afresh", () => {
  const channels = [
    [1024, -1024, 512, 0],
    [0, 1, 2, 3],
    [-3, 0, 0, 30_000],
    [1024, 1024, 0, 0],
    [-2048, 5, 6, 7],
  ];
  const file = channels.flatMap((c) => {
    const zigzag = [c[0], c[1] - c[0], c[2], c[3] - c[2]].map((d) => (d << 1) ^ (d >> 31));
    return [...zigzag.map((v) => v & 255), ...zigzag.map((v) => (v >>> 8) & 255)];
  });
  const meta = { dims: [2, 2, 1], packed_step: 1 / 1024 } as unknown as VelocityMeta;
  const out = new Uint16Array(unpackAir(meta, new Uint8Array(file).buffer));
  const read = (i: number) => DataUtils.fromHalfFloat(out[i]);
  expect([0, 4, 8, 12].map(read)).toEqual([1, -1, 0.5, 0]);
  expect([3, 7, 11, 15].map(read)).toEqual([1, 1, 0, 0]);
  expect(read(16)).toBe(-2);
  expect(out.length).toBe(20);
});
