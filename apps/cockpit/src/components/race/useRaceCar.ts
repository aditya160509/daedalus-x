import { clampedSampleAt } from "./raceMath";

export interface RaceTrace {
  time: readonly number[];
  position: readonly number[];
}

/** Car position at a cursor time; holds at the line once the run has ended. */
export function positionAt(t: number, trace: RaceTrace): number | null {
  return clampedSampleAt(t, trace.time, trace.position);
}
