import { MathUtils } from "three/webgpu";

export type RaceCamera =
  | "auto"
  | "chase"
  | "side"
  | "front"
  | "onboard"
  | "top"
  | "finish"
  | "free";

export interface Shot {
  /** Changes when the picture should cut instead of glide. */
  id: string;
  position: [number, number, number];
  target: [number, number, number];
  fov: number;
  /** Hand-held shake, 0 to 1. */
  shake: number;
}

export interface CarState {
  /** Nose position from the start line, metres. */
  x: number;
  /** Nose position of whichever car is behind. */
  rear: number;
  /** Speed over peak speed, 0 to 1. */
  pace: number;
  trackM: number;
  /** Lane centre of the main car. */
  lane: number;
}

const lerp = MathUtils.lerp;

/** Every camera is a pure function of where the cars are, so scrubbing shows the same film. */
export function shotFor(mode: Exclude<RaceCamera, "free">, car: CarState): Shot {
  const { x, rear, pace, trackM, lane } = car;
  if (mode === "chase")
    return {
      id: "chase",
      position: [x - 0.44 - 0.08 * pace, 0.108, lane * 0.55],
      target: [x + 0.7, 0.03, 0],
      fov: lerp(40, 62, pace),
      shake: 0.35 * pace,
    };
  if (mode === "onboard")
    return {
      id: "onboard",
      position: [x - 0.142, 0.068, lane],
      target: [x + 0.6, 0.026, lane * 0.8],
      fov: lerp(58, 78, pace),
      shake: 0.8 * pace,
    };
  if (mode === "side")
    return {
      id: "side",
      position: [x - 0.08, 0.075, 0.6],
      target: [x - 0.12, 0.04, 0],
      fov: 40,
      shake: 0.25 * pace,
    };
  if (mode === "front")
    return {
      id: "front",
      position: [x + 0.34, 0.034, lane + 0.2],
      target: [x - 0.12, 0.036, lane + 0.02],
      fov: 38,
      shake: 0.45 * pace,
    };
  if (mode === "top")
    return {
      id: "top",
      position: [x - 0.75, 1.15, 0.45],
      target: [x + 0.15, 0, 0],
      fov: 40,
      shake: 0.05,
    };
  if (mode === "finish") {
    const seen = Math.min(trackM + 0.1, (2 * x + rear) / 3);
    return {
      id: "finish",
      position: [trackM + 0.6, 0.05, 0.29],
      target: [seen, 0.03, 0],
      // Zoomed so the car keeps about the same size until it flashes past.
      fov: MathUtils.clamp(
        2 * MathUtils.RAD2DEG * Math.atan(0.24 / Math.max(0.1, trackM + 0.6 - x)),
        6,
        46,
      ),
      shake: 0,
    };
  }
  // Director: one race told in six shots, each cut where the last one runs out of story.
  const p = x / trackM;
  if (p < 0.004)
    return {
      id: "grid",
      position: [-0.62, 0.115, 0.3],
      target: [0.25, 0.07, -0.02],
      fov: 46,
      shake: 0,
    };
  if (p < 0.09) return { ...shotFor("front", car), id: "launch" };
  if (p < 0.27) return { ...shotFor("chase", car), id: "away" };
  if (p < 0.47) {
    const post = trackM * 0.4;
    return {
      id: "pan",
      position: [post, 0.05, 0.5],
      target: [x - 0.1, 0.035, 0],
      fov: 34,
      shake: 0.2,
    };
  }
  if (p < 0.64) return { ...shotFor("side", car), id: "duel" };
  if (p < 0.8) return { ...shotFor("onboard", car), id: "cockpit" };
  return { ...shotFor("finish", car), id: "line" };
}

/** Where a car is for the picture: the trace up to the line, then a short run into the catch net. */
export function coastedPosition(x: number, trackM: number, sinceFinish: number, lineSpeed: number) {
  if (sinceFinish <= 0) return Math.min(x, trackM);
  const stop = 0.055; // seconds; cosmetic, no result reads it
  return trackM + lineSpeed * stop * (1 - Math.exp(-sinceFinish / stop));
}
