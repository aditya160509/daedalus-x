import { expect, it } from "vitest";
import { parseDensity, readableIds } from "./decision";

it("reads design ids as words", () => {
  expect(readableIds("Lowest drag picks design-114, we picked design-40, worth +3.8 points")).toBe(
    "Lowest drag picks design 114, we picked design 40, worth +3.8 points",
  );
  expect(readableIds("design-40", true)).toBe("Design 40");
});

it("keeps an empty density unknown and rejects nonsense", () => {
  expect(parseDensity(" ")).toBeNull();
  expect(parseDensity("160")).toBe(160);
  expect(parseDensity("0")).toBeUndefined();
  expect(parseDensity("foam")).toBeUndefined();
  expect(parseDensity("9000")).toBeUndefined();
});
