import { BoxGeometry, SphereGeometry } from "three";
import { expect, test } from "vitest";
import { smoothNormals } from "./smoothNormals";

test("a box keeps its hard edges", () => {
  const n = smoothNormals(new BoxGeometry(0.1, 0.1, 0.1), 0.6).getAttribute("normal").array;
  for (let i = 0; i < n.length; i += 3)
    expect(Math.max(Math.abs(n[i]), Math.abs(n[i + 1]), Math.abs(n[i + 2]))).toBeCloseTo(1, 5);
});

test("a split-up sphere shades smoothly", () => {
  const ball = smoothNormals(new SphereGeometry(0.05, 48, 32).toNonIndexed(), 0.6);
  const p = ball.getAttribute("position").array;
  const n = ball.getAttribute("normal").array;
  for (let i = 0; i < n.length; i += 3)
    expect((p[i] * n[i] + p[i + 1] * n[i + 1] + p[i + 2] * n[i + 2]) / 0.05).toBeGreaterThan(0.998);
});
