/** The camera and the light, as poses pinned to places in the page. */
export interface Pose {
  /** Camera position and what it looks at. */
  p: [number, number, number];
  t: [number, number, number];
  fov: number;
  /** Moves the picture sideways, in screen widths, to leave room for words. */
  shift: number;
  /** Background: sky and floor. */
  sky: string;
  floor: string;
  /** Brightness of the studio and of the lamp with the hard shadow. */
  studio: number;
  lamp: number;
  shadow: number;
}

export interface Key {
  scene: string;
  /** 0 when the scene's top reaches the top of the screen, 1 when its end does. */
  at: number;
  pose: Partial<Pose>;
}

const PAPER = { sky: "#e4e4df", floor: "#f2f1ec" };
const INK = { sky: "#071a1d", floor: "#12353a" };
const TEAL = { sky: "#043a42", floor: "#0b6f7b" };
const DEEP = { sky: "#020b0d", floor: "#0a2f34" };

export const START: Pose = {
  p: [-2.05, 0.44, 5.75], t: [0.0, 0.46, 0], fov: 21, shift: 0,
  ...PAPER, studio: 1, lamp: 1.2, shadow: 0.85,
};

export const KEYS: Key[] = [
  { scene: "xray", at: 0, pose: {} },
  { scene: "xray", at: 0.42, pose: { p: [-1.7, 0.42, 5.3], t: [0, 0.4, 0] } },
  { scene: "xray", at: 1, pose: { p: [-3.0, 0.72, 4.4], t: [-0.35, 0.28, 0], ...INK, studio: 0.8, lamp: 1.6, shadow: 0.5 } },

  { scene: "carve", at: 0.22, pose: { p: [-3.3, 0.85, 3.7], t: [-0.5, 0.26, 0] } },
  { scene: "carve", at: 0.55, pose: { p: [-1.6, 0.95, 4.2], t: [0.05, 0.26, 0] } },
  { scene: "carve", at: 0.86, pose: { p: [1.9, 0.9, 4.1], t: [0.2, 0.3, 0] } },
  { scene: "carve", at: 1, pose: { p: [-1.2, 0.7, 4.9], t: [0, 0.32, 0], sky: "#052f35", floor: "#0b5e68", studio: 0.95, lamp: 1.5, shadow: 0.6 } },

  { scene: "apart", at: 0.06, pose: { p: [-2.4, 1.5, 5.4], t: [0, 0.4, 0], ...TEAL, studio: 1.05, lamp: 1.7, shadow: 0.35 } },
  { scene: "apart", at: 0.2, pose: { p: [-3.45, 1.95, 5.9], t: [0, 0.36, 0.05], fov: 25 } },
  { scene: "apart", at: 0.27, pose: { p: [-3.45, 1.95, 5.9], t: [0, 0.36, 0.05], fov: 25 } },
  { scene: "apart", at: 0.36, pose: { p: [-3.35, 0.98, 2.35], t: [-1.72, 0.42, 0], fov: 22, shift: 0.2 } },
  { scene: "apart", at: 0.42, pose: { p: [-3.2, 0.92, 2.5], t: [-1.72, 0.42, 0], shift: 0.2 } },
  { scene: "apart", at: 0.5, pose: { p: [0.9, 0.66, 2.9], t: [-0.66, 0.5, 0.95], shift: 0.2 } },
  { scene: "apart", at: 0.56, pose: { p: [0.75, 0.68, 3.0], t: [-0.66, 0.5, 0.95], shift: 0.2 } },
  { scene: "apart", at: 0.64, pose: { p: [-1.9, 1.75, 2.1], t: [-0.2, 1.17, 0], shift: 0.2 } },
  { scene: "apart", at: 0.69, pose: { p: [-1.7, 1.72, 2.25], t: [-0.2, 1.17, 0], shift: 0.2 } },
  { scene: "apart", at: 0.76, pose: { p: [0.5, 0.36, 1.35], t: [-0.05, 0.05, 0], shift: -0.2 } },
  { scene: "apart", at: 0.81, pose: { p: [0.42, 0.4, 1.4], t: [-0.05, 0.05, 0], shift: -0.2 } },
  { scene: "apart", at: 0.89, pose: { p: [3.0, 1.75, 2.7], t: [1.64, 1.26, 0], shift: 0.2 } },
  { scene: "apart", at: 0.94, pose: { p: [2.85, 1.72, 2.85], t: [1.64, 1.26, 0], shift: 0.2 } },

  { scene: "snap", at: 0.12, pose: { p: [-3.6, 1.9, 6.6], t: [0, 0.55, 0], fov: 25, shift: 0 } },
  { scene: "snap", at: 0.55, pose: { p: [-2.7, 0.95, 4.7], t: [0, 0.3, 0], fov: 23, sky: "#042a30", floor: "#0a4a52", studio: 0.9, lamp: 1.4, shadow: 0.7 } },
  { scene: "snap", at: 1, pose: { p: [-3.0, 0.62, 4.4], t: [0.25, 0.32, 0], ...DEEP, studio: 0.5, lamp: 0.9, shadow: 0.8 } },

  { scene: "wind", at: 0.35, pose: { p: [-3.2, 0.72, 4.5], t: [0.35, 0.34, 0], fov: 25 } },
  { scene: "wind", at: 0.68, pose: { p: [-0.6, 1.5, 5.0], t: [0.5, 0.3, 0] } },
  { scene: "wind", at: 1, pose: { p: [2.7, 0.6, 3.4], t: [0.0, 0.3, 0], ...PAPER, studio: 1, lamp: 1.3, shadow: 0.9 } },

  { scene: "launch", at: 0.16, pose: { p: [3.1, 0.62, 2.35], t: [-0.6, 0.24, 0], fov: 30 } },
  { scene: "launch", at: 0.8, pose: { p: [2.3, 0.42, 2.7], t: [-0.8, 0.26, 0], fov: 38 } },
  { scene: "launch", at: 1, pose: { p: [-1.9, 0.7, 4.7], t: [0, 0.26, 0], fov: 23 } },

  { scene: "size", at: 0.16, pose: { p: [-1.5, 1.6, 5.2], t: [0, 0.2, 0], fov: 24, lamp: 1.2 } },
  { scene: "size", at: 0.46, pose: { p: [-1.0, 5.0, 5.2], t: [0.1, 0, 0.35], fov: 27, studio: 1.1 } },
  { scene: "size", at: 1, pose: { p: [-0.6, 6.6, 5.4], t: [0.1, 0, 0.5], fov: 28 } },

  { scene: "partners", at: 0, pose: { p: [0.6, 0.55, 4.3], t: [0.15, 0.3, 0], fov: 22, shift: 0.17, ...TEAL, studio: 1.05, lamp: 1.5, shadow: 0.7 } },
  { scene: "partners", at: 0.6, pose: { p: [0.9, 0.62, 4.0], t: [0.2, 0.3, 0], shift: 0.17 } },
  { scene: "end", at: 0.15, pose: { p: [-1.9, 0.44, 5.75], t: [0, 0.46, 0], fov: 21, shift: 0, ...PAPER, studio: 1, lamp: 1.2, shadow: 0.85 } },
  { scene: "end", at: 1, pose: { p: [-2.05, 0.44, 5.6], t: [0, 0.46, 0] } },
];
