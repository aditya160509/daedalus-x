import { expect, test } from "vitest";
import { DataUtils } from "three/webgpu";
import type { VelocityMeta } from "@/lib/api/viz";
import { flowField, traceStreamline } from "./flowField";

function uniform(u: number, valid = () => 1) {
  const dims = [5, 3, 3] as [number, number, number];
  const data = new Uint16Array(5 * 3 * 3 * 4);
  for (let i = 0; i < 45; i++) {
    data[4 * i] = DataUtils.toHalfFloat(u);
    data[4 * i + 3] = DataUtils.toHalfFloat(valid());
  }
  const meta = { dims, origin_m: [0, -0.1, 0], spacing_m: [0.1, 0.1, 0.1] } as VelocityMeta;
  return flowField(meta, data.buffer);
}

test("air outside the solved box is plain free stream", () => {
  expect(uniform(0.5).sample(9, 0, 0)).toEqual({ u: 1, v: 0, w: 0, valid: 1 });
  expect(uniform(0.5).sample(0.2, 0, 0.1).u).toBeCloseTo(0.5, 3);
});

test("travel time follows the local air speed", () => {
  const line = traceStreamline(uniform(0.5), [0, 0, 0.1], 0.3);
  expect(line.time.at(-1)! / line.points.at(-1)![0]).toBeCloseTo(2, 1);
});

test("a streamline stops at a solid cell", () => {
  expect(
    traceStreamline(
      uniform(1, () => 0),
      [0.1, 0, 0.1],
      0.3,
    ).points,
  ).toHaveLength(0);
});

test("rejects a field whose size does not match its description", () => {
  const meta = { dims: [2, 2, 2], origin_m: [0, 0, 0], spacing_m: [1, 1, 1] } as VelocityMeta;
  expect(() => flowField(meta, new ArrayBuffer(8))).toThrow(/expected 32/);
});
