import { describe, expect, it } from "vitest";
import { hypotheticalMargin } from "./DimensionalWhatIf";

describe("dimensional what-if", () => {
  it("uses signed headroom to the nearest applicable limit", () => {
    expect(hypotheticalMargin(13, 10, 15)).toBe(2);
    expect(hypotheticalMargin(16, null, 15)).toBe(-1);
    expect(hypotheticalMargin(10, 10, null)).toBe(0);
    expect(hypotheticalMargin(10, null, null)).toBeNull();
  });
});
