import { expect, it } from "vitest";
import { change, nominalSetup, SLIDERS, toWhatIf } from "./tryToBreak";

const car = { massG: 55, trackM: 20, cdaCm2: 15, crr: 0.02, rho: 1.204 };

it("starts at nominal, inside every slider, and converts to SI", () => {
  const setup = nominalSetup(car, 0.25);
  for (const { key, min, max } of SLIDERS) {
    expect(setup[key]).toBeGreaterThanOrEqual(min);
    expect(setup[key]).toBeLessThanOrEqual(max);
  }
  const input = toWhatIf({ ...setup, spinG: 5 });
  expect(input.mass_kg).toBeCloseTo(0.055);
  expect(input.cda_m2).toBeCloseTo(0.0015);
  expect(input.rotating_mass_kg).toBeCloseTo(0.005);
  expect(input.reaction_mean_s).toBeCloseTo(0.25);
});

it("words the change", () => {
  expect(change(12.4, 0, "ms", "slower", "faster")).toBe("12 ms slower");
  expect(change(-3.26, 1, "points", "more", "fewer")).toBe("3.3 points fewer");
  expect(change(0.02, 0, "ms", "slower", "faster")).toBe("No change");
});
