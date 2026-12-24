import { expect, it } from "vitest";
import { trackCsv } from "./trackPoints";

it("scales to millimetres, flips y and orders by time", () => {
  const csv = trackCsv(
    [
      { t: 0.2, nose: [20, 90], tail: [10, 90] },
      { t: 0.1, nose: [10, 100], tail: [0, 100] },
    ],
    2,
    100,
  );
  expect(csv.split("\n").slice(1)).toEqual([
    "0.10000,20.00,0.00,0.00,0.00",
    "0.20000,40.00,20.00,20.00,20.00",
  ]);
});
