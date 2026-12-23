import { expect, test } from "vitest";
import { mergeLayout } from "./boardLayout";

const defaults = [
  { id: "a", span: 6, height: 300 },
  { id: "b", span: 12 },
];

test("keeps saved order and size, drops unknown panels and appends new ones", () => {
  const saved = JSON.stringify([
    { id: "gone", span: 4 },
    { id: "a", span: 99, height: 20, hidden: true },
    { id: "a", span: 4 },
  ]);
  expect(mergeLayout(defaults, saved)).toEqual([
    { id: "a", span: 12, height: 180, hidden: true },
    { id: "b", span: 12, height: null, hidden: false },
  ]);
});

test("falls back to the defaults when the saved value is unreadable", () => {
  for (const raw of ["", "{", "null", "3"])
    expect(mergeLayout(defaults, raw).map((panel) => panel.id)).toEqual(["a", "b"]);
});
