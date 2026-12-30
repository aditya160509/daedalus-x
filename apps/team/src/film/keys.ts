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

export const START: Pose = { p: [-2.5, 0.4, 5.6], t: [0.02, 0.62, 0], fov: 20, shift: 0, studio: 0.2, lamp: 0.12, near: 0, blur: 0.35 };

/** A cut is two poses one pixel apart. */
const CUT = 0.0001;

export const KEYS: Key[] = [
  { scene: "hero", at: 0, pose: {} },
  { scene: "hero", at: 0.45, pose: { p: [-2.7, 0.42, 5.3] } },
  { scene: "fire", at: 0.1, pose: { p: [1.7, 0.42, 5.2], t: [0.5, 0.36, 0], fov: 25, studio: 0.45, lamp: 0.5, blur: 0.8 } },
  { scene: "fire", at: 0.75, pose: { p: [2.5, 0.6, 4.8], t: [0.45, 0.36, 0], fov: 26 } },

  { scene: "apart", at: 0.04, pose: { p: [-1.2, 1.2, 5.9], t: [0.1, 0.36, 0], fov: 22, studio: 1, lamp: 1, blur: 0 } },
  { scene: "apart", at: 0.24, pose: { p: [-3.3, 1.7, 5.7], t: [0, 0.42, 0.05], fov: 22 } },
  { scene: "apart", at: 0.36, pose: { p: [-2.7, 2.0, 5.9], t: [0, 0.42, 0.05] } },
  { scene: "apart", at: 0.62, pose: { p: [0, 6.3, 0.65], t: [0, 0, 0.05], fov: 21 } },
  { scene: "apart", at: 0.84, pose: { p: [0, 6.4, 0.09], t: [0, 0, 0.05], fov: 21 } },
  { scene: "apart", at: 1, pose: { p: [-1.9, 3.6, 5.4], t: [0, 0.25, 0], fov: 23, lamp: 0.8 } },

  { scene: "wind", at: 0.14, pose: { p: [-2.9, 0.62, 5.2], t: [0.3, 0.33, 0], fov: 22, studio: 0.5, lamp: 0.5 } },
  { scene: "wind", at: 0.7, pose: { p: [-1.5, 1.0, 5.4], t: [0.36, 0.3, 0] } },
  { scene: "wind", at: 1, pose: { p: [-0.6, 0.7, 4.6], t: [0.2, 0.3, 0] } },

  // The run is cut like a race film: beside the wheel, wide at the nose, low behind the car.
  { scene: "run", at: 0.05, pose: { p: [-1.62, 0.17, 1.5], t: [-0.5, 0.2, 0.2], fov: 36, shift: 0.1, studio: 0.34, lamp: 0.1, near: -0.15, blur: 1.6 } },
  { scene: "run", at: 0.25, pose: { p: [-1.75, 0.2, 1.36], t: [-0.42, 0.2, 0.2] } },
  { scene: "run", at: 0.25 + CUT, pose: { p: [-1.72, 0.2, 0.6], t: [0.1, 0.24, 0.02], fov: 60, shift: 0.14, studio: 0.18, near: -0.7, blur: 0.8 } },
  { scene: "run", at: 0.47, pose: { p: [-1.5, 0.16, 0.5], t: [0.1, 0.25, 0.02], fov: 64 } },
  { scene: "run", at: 0.47 + CUT, pose: { p: [3.1, 0.42, 1.15], t: [-0.6, 0.4, 0], fov: 36, shift: 0.06, near: 0, blur: 0.8 } },
  { scene: "run", at: 0.74, pose: { p: [2.7, 0.34, 0.95], t: [-0.7, 0.4, 0], fov: 42 } },
  { scene: "run", at: 0.95, pose: { p: [-2.6, 0.7, 4.2], t: [0, 0.3, 0], fov: 25, shift: 0, studio: 0.5, lamp: 0.5, blur: 0 } },

  { scene: "wings", at: 0.22, pose: { p: [-6.6, 0.62, 0.6], t: [0, 0.52, 0], fov: 21 } },
  { scene: "wings", at: 0.44, pose: { p: [-6.9, 0.5, 0], t: [0, 0.56, 0], fov: 15.5 } },
  { scene: "wings", at: 1, pose: { p: [-7.1, 0.5, 0], t: [0, 0.56, 0], fov: 15.5 } },

  { scene: "partners", at: -1.2, pose: { p: [0.6, 0.55, 5.2], t: [0.05, 0.3, 0], fov: 22, shift: 0.2 } },
  { scene: "partners", at: 1, pose: { p: [0.2, 0.6, 5.2], t: [0.05, 0.3, 0], shift: 0.2 } },
];

/**
 * Where the floor changes colour: black is time running, white is time standing still. It is wiped from
 * one side to the other, never faded.
 */
export const FLOORS: { scene: string; at: number; dark: number }[] = [
  { scene: "apart", at: 0.0, dark: 0 },
  { scene: "wind", at: 0, dark: 1 },
];
