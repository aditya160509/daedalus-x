import { expect, test } from "vitest";
import { coastedPosition, shotFor } from "./cameras";

const car = { rear: 0, pace: 0.5, trackM: 20, lane: -0.09 };

test("the director cuts six times and ends on the line", () => {
  const ids: string[] = [];
  for (let x = 0; x <= 20; x += 0.05) {
    const { id } = shotFor("auto", { ...car, x });
    if (ids.at(-1) !== id) ids.push(id);
  }
  expect(ids).toEqual(["grid", "launch", "away", "pan", "duel", "cockpit", "line"]);
});

test("no camera sits below the track or outside the barriers", () => {
  for (const mode of ["auto", "chase", "side", "front", "onboard", "top", "finish"] as const)
    for (let x = 0; x <= 20; x += 0.5) {
      const { position } = shotFor(mode, { ...car, x });
      expect(position[1]).toBeGreaterThan(0.02);
      expect(Math.abs(position[2])).toBeLessThan(0.66);
    }
});

test("coasting starts at the line without a jump and stops before the net", () => {
  expect(coastedPosition(20, 20, 0, 23)).toBe(20);
  expect(coastedPosition(20, 20, 0.001, 23)).toBeCloseTo(20.023, 2);
  expect(coastedPosition(20, 20, 9, 23)).toBeLessThan(21.5);
});
