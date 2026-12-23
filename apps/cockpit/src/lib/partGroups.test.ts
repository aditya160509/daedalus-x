import { expect, it } from "vitest";
import { groupParts, massBalance } from "./partGroups";

const part = (label: string, cm3: number, x: number) => ({
  label,
  volume_m3: cm3 * 1e-6,
  centroid_m: [x, 0, 0.01] as [number, number, number],
});
const parts = [
  part("f1_wheel_front-left_v3", 4, 0.04),
  part("f1_wheel_Back-right_v4", 4, 0.16),
  part("Main_Body_-_Sputnik_v43", 100, 0.1),
];

it("adds matching parts together, biggest first", () => {
  expect(groupParts(parts, "Sputnik.step").map((k) => [k.name, k.count])).toEqual([
    ["Main body", 1],
    ["Wheel", 2],
  ]);
});

it("needs every density before it states a mass", () => {
  expect(massBalance(parts, "Sputnik.step", { "Main body": "200" })).toBeNull();
  const balance = massBalance(parts, "Sputnik.step", { "Main body": "200", Wheel: "1000" });
  expect(balance?.massG).toBeCloseTo(28);
  expect(balance?.centreMm?.[0]).toBeCloseTo(100);
});
