export type Point = [number, number];

export interface Frame {
  t: number;
  nose: Point;
  tail: Point;
}

/** Clicked video pixels (y down) to the CSV the camera tool reads (millimetres, y up). */
export function trackCsv(frames: readonly Frame[], mmPerPx: number, videoHeight: number): string {
  const mm = ([x, y]: Point) =>
    `${(x * mmPerPx).toFixed(2)},${((videoHeight - y) * mmPerPx).toFixed(2)}`;
  const rows = frames
    .toSorted((a, b) => a.t - b.t)
    .map((f) => `${f.t.toFixed(5)},${mm(f.nose)},${mm(f.tail)}`);
  return ["t_s,nose_x_mm,nose_y_mm,rear_x_mm,rear_y_mm", ...rows].join("\n");
}
