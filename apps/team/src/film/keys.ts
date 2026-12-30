/** The camera and the light, as poses pinned to places in the page. */
export interface Pose {
  p: [number, number, number];
  t: [number, number, number];
  fov: number;
  /** Moves the picture sideways, in screen widths, to leave room for words. */
  shift: number;
  /** Brightness of the studio and of the one lamp that casts shadows. */
  studio: number;
  lamp: number;
  /** The lens: focus this much behind (or before) the point looked at, and how fast the rest melts. */
  near: number;
  blur: number;
}

export interface Key {
  scene: string;
  /** 0 when the scene's top reaches the top of the screen, 1 when its end does. */
  at: number;
  pose: Partial<Pose>;
}

/** The crest: the car seen from the very front, under five lamps. The film starts and ends on this picture. */
export const START: Pose = { p: [-6.9, 0.52, 0], t: [0, 0.5, 0], fov: 15.5, shift: 0, studio: 0.05, lamp: 0, near: -0.5, blur: 0.7 };

/** A cut is two poses one pixel apart. */
const CUT = 0.0001;

export const KEYS: Key[] = [
  { scene: "hero", at: 0, pose: {} },
  { scene: "hero", at: 0.6, pose: { p: [-6.3, 0.47, 0], t: [0, 0.47, 0] } },

  // The pin, closer than an eye could get. Then the gas takes the lens, and we cut to the side.
  { scene: "hero", at: 0.6 + CUT, pose: { p: [2.12, 0.47, 0.86], t: [1.05, 0.36, 0], fov: 23, studio: 0.32, lamp: 0.5, near: -0.05, blur: 1.9 } },
  { scene: "fire", at: 0.5, pose: { p: [1.86, 0.43, 0.7], t: [1.02, 0.36, 0], fov: 23 } },
  { scene: "fire", at: 0.5 + CUT, pose: { p: [1.5, 0.4, 5.1], t: [0.5, 0.36, 0], fov: 25, studio: 0.42, near: 0, blur: 0.8 } },
  { scene: "fire", at: 0.97, pose: { p: [2.6, 0.56, 4.5], t: [0.45, 0.36, 0], fov: 26 } },

  // Time stands still. The camera does not: it goes in between the parts, and the focus with it.
  { scene: "apart", at: 0.0, pose: { p: [-2.0, 0.55, 4.5], t: [0, 0.33, 0], fov: 23, studio: 0.42, lamp: 0.6, blur: 0.6 } },
  { scene: "apart", at: 0.15, pose: { p: [-2.3, 0.6, 4.2], t: [0, 0.36, 0], fov: 23 } },
  { scene: "apart", at: 0.25, pose: { p: [-3.0, 0.72, 2.1], t: [-1.1, 0.72, 0.1], fov: 30, near: 0.1, blur: 1.7 } },
  { scene: "apart", at: 0.36, pose: { p: [-0.75, 1.15, 2.2], t: [0.05, 0.9, 0], fov: 34, near: 0, blur: 1.5 } },
  { scene: "apart", at: 0.46, pose: { p: [1.5, 1.05, 2.4], t: [0.95, 0.72, 0], fov: 32, near: 0 } },
  { scene: "apart", at: 0.57, pose: { p: [0.9, 5.0, 2.9], t: [0, 0.2, 0], fov: 24, studio: 1, lamp: 1, blur: 0 } },
  { scene: "apart", at: 0.68, pose: { p: [0, 6.3, 0.65], t: [0, 0, 0.05], fov: 21 } },
  { scene: "apart", at: 0.86, pose: { p: [0, 6.4, 0.09], t: [0, 0, 0.05], fov: 21 } },
  { scene: "apart", at: 1, pose: { p: [-2.9, 1.3, 4.4], t: [-0.2, 0.3, 0], fov: 26, studio: 0.6, lamp: 0.6 } },

  // Along one line of air: from the nose, over the body, into the curl behind.
  { scene: "wind", at: 0.12, pose: { p: [-3.0, 0.5, 2.0], t: [-0.8, 0.27, 0], fov: 34, studio: 0.42, lamp: 0.5, near: -0.2, blur: 0.8 } },
  { scene: "wind", at: 0.42, pose: { p: [-0.9, 0.98, 2.6], t: [0.05, 0.34, 0], fov: 33 } },
  { scene: "wind", at: 0.68, pose: { p: [1.2, 0.9, 2.4], t: [0.7, 0.4, 0], fov: 34 } },
  { scene: "wind", at: 0.97, pose: { p: [3.3, 0.6, 1.5], t: [0.7, 0.36, 0], fov: 35 } },

  // Six shots, each shorter than the last. The car is always in the middle, so no eye has to search.
  { scene: "run", at: 0.0, pose: { p: [-1.62, 0.17, 1.55], t: [-0.42, 0.2, 0.2], fov: 38, studio: 0.32, lamp: 0.1, near: -0.15, blur: 1.6 } },
  { scene: "run", at: 0.17, pose: { p: [-1.75, 0.2, 1.4], t: [-0.38, 0.2, 0.2] } },
  { scene: "run", at: 0.17 + CUT, pose: { p: [-2.05, 0.24, 0.42], t: [0, 0.25, 0], fov: 50, studio: 0.3, near: -0.7, blur: 0.8 } },
  { scene: "run", at: 0.31, pose: { p: [-1.75, 0.17, 0.36], t: [0, 0.25, 0], fov: 56 } },
  { scene: "run", at: 0.31 + CUT, pose: { p: [1.95, 0.17, 1.15], t: [0.55, 0.22, 0.12], fov: 40, studio: 0.3, near: -0.1, blur: 1.5 } },
  { scene: "run", at: 0.42, pose: { p: [1.75, 0.2, 1.05], t: [0.5, 0.22, 0.12] } },
  { scene: "run", at: 0.42 + CUT, pose: { p: [-0.7, 2.05, 0.8], t: [0, 0.1, 0], fov: 52, studio: 0.34, near: 0, blur: 0.4 } },
  { scene: "run", at: 0.51, pose: { p: [-0.35, 2.1, 0.7], t: [0, 0.1, 0] } },
  { scene: "run", at: 0.51 + CUT, pose: { p: [0.2, 0.27, 2.3], t: [0, 0.26, 0], fov: 44, blur: 0.8 } },
  { scene: "run", at: 0.58, pose: { p: [-0.25, 0.25, 2.1], t: [0, 0.26, 0] } },
  { scene: "run", at: 0.58 + CUT, pose: { p: [3.0, 0.4, 0.5], t: [0, 0.32, 0], fov: 38, studio: 0.3, near: -0.6 } },
  { scene: "run", at: 0.76, pose: { p: [2.2, 0.3, 0.32], t: [0, 0.3, 0], fov: 52 } },

  { scene: "run", at: 0.79, pose: { ...START, blur: 0.5 } },
  { scene: "wings", at: 0.26, pose: { p: [-7.3, 0.6, 0], t: [0, 0.6, 0], fov: 18.5 } },
  { scene: "wings", at: 0.42, pose: {} },
  { scene: "wings", at: 0.56, pose: { p: [-7.6, 0.5, 0], t: [0, 0.3, 0], fov: 21 } },
  { scene: "wings", at: 1, pose: {} },

  { scene: "partners", at: -1.2, pose: { p: [0.6, 0.55, 5.2], t: [0.05, 0.3, 0], fov: 22, shift: 0.2, studio: 0.5, lamp: 0.5, near: 0, blur: 0 } },
  { scene: "partners", at: 1, pose: { p: [0.2, 0.6, 5.2], t: [0.05, 0.3, 0], shift: 0.2 } },
];

/**
 * Where the floor changes colour: black is time running, white is time standing still. It is wiped from
 * one side to the other, never faded.
 */
export const FLOORS: { scene: string; at: number; dark: number }[] = [
  { scene: "apart", at: 0.52, dark: 0 },
  { scene: "wind", at: 0, dark: 1 },
];

/** One beat of the team's track, in seconds. The opening is cut to it. */
export const BEAT = 60 / 87.4;

type P3 = [number, number, number];
type Move = [from: P3, over: P3, to: P3];

/** A detail in the dark. The camera and the light each travel on a curve, and never at the same pace. */
export interface Detail {
  from: number;
  to: number;
  eye: Move;
  look: Move;
  fov: [number, number];
  near: number;
  blur: number;
  light: { at: Move; to: P3; up: P3; size: [number, number]; power: number; edge: number };
}

/**
 * The opening in beats, every cut on a snare. Two lines of light in a black room. Four details, each so
 * close that you cannot tell how small the car is. The door, and a black shape. The crest, and the flash.
 * Then the whole house.
 */
export const LINES = { from: 0.6, to: 4.5 };
export const DETAILS: Detail[] = [
  // The spine: only the upper edge of the car, against nothing.
  { from: 4.5, to: 8.5, fov: [24, 22], near: 0, blur: 1.3,
    eye: [[-0.62, 0.5, 1.12], [-0.2, 0.46, 1.2], [0.28, 0.44, 1.14]], look: [[0.08, 0.5, 0], [0.4, 0.51, 0], [0.74, 0.52, 0]],
    light: { at: [[-1.6, 1.15, -0.75], [0, 1.3, -0.7], [1.3, 1.1, -0.65]], to: [0.4, 0.4, 0], up: [0, 1, 0], size: [1.5, 0.12], power: 34, edge: 5 } },
  // Along the flank, past a front wheel that is as tall as a house.
  { from: 8.5, to: 12.5, fov: [44, 36], near: -0.12, blur: 1.5,
    eye: [[-1.42, 0.13, 0.6], [-1.05, 0.12, 0.78], [-0.5, 0.15, 0.82]], look: [[-0.5, 0.19, 0.28], [-0.25, 0.2, 0.24], [0.35, 0.23, 0.14]],
    light: { at: [[-1.9, 0.5, 1.2], [-0.8, 0.75, 1.75], [0.7, 0.8, 1.6]], to: [-0.1, 0.2, 0.2], up: [0, 1, 0], size: [1.7, 0.14], power: 30, edge: 3 } },
  // Straight down, nose to tail, while the light crosses from one side to the other.
  { from: 12.5, to: 16.5, fov: [27, 27], near: 0, blur: 0.9,
    eye: [[-0.82, 1.75, 0.16], [-0.1, 1.7, 0.16], [0.55, 1.75, 0.16]], look: [[-0.82, 0.25, 0], [-0.1, 0.25, 0], [0.55, 0.25, 0]],
    light: { at: [[-0.4, 1.25, -1.5], [0, 1.7, 0], [0.4, 1.1, 1.4]], to: [0, 0.25, 0], up: [0, 1, 0.01], size: [3.6, 0.16], power: 30, edge: 0 } },
  // The one small hole that all the power comes out of.
  { from: 16.5, to: 18.5, fov: [21, 17], near: 0, blur: 1.6,
    eye: [[1.95, 0.5, 0.62], [1.95, 0.46, 0.52], [1.92, 0.43, 0.42]], look: [[1, 0.35, 0], [1, 0.35, 0], [1, 0.35, 0]],
    light: { at: [[2.7, 0.9, -1], [2.7, 1.1, -0.2], [2.5, 1, 0.7]], to: [1, 0.35, 0], up: [0, 1, 0], size: [1.1, 0.16], power: 34, edge: 9 } },
];
/** The door begins to sink; the cut to the crest; the flash on it; the cut to the arena. */
export const DOOR = { bang: 18.5, crest: 22.5, flash: 24.5, arena: 26.5 };
export const STRIKES = [30.5, 32.5, 34.5, 36.5, 38.5];
export const REST = 42.5;
