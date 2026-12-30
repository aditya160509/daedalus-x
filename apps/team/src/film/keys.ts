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
  /** The coloured lamp on the wall: its colour and place on the screen, 0 to 1. */
  glow: string;
  lampX: number;
  lampY: number;
  /** Beams in the air, and how polished the floor is. */
  beam: number;
  gloss: number;
}

export interface Key {
  scene: string;
  /** 0 when the scene's top reaches the top of the screen, 1 when its end does. */
  at: number;
  pose: Partial<Pose>;
}

const PAPER = { sky: "#cfd2cc", floor: "#f3f1ea", glow: "#fffaf0", lampX: 0.42, lampY: 0.3, beam: 0.05, gloss: 0.16 };
const INK = { sky: "#04161a", floor: "#0c2b30", glow: "#5a2208", lampX: 0.72, lampY: 0.42, beam: 0.16, gloss: 0.3 };
const TEAL = { sky: "#03262d", floor: "#07505a", glow: "#12a0a4", lampX: 0.56, lampY: 0.4, beam: 0.05, gloss: 0.3 };
const DEEP = { sky: "#010a0d", floor: "#05222a", glow: "#0b4a5c", lampX: 0.3, lampY: 0.5, beam: 0.1, gloss: 0.42 };
const DAWN = { sky: "#c9d3d0", floor: "#f5e6d6", glow: "#ffb27a", lampX: 0.1, lampY: 0.44, beam: 0.05, gloss: 0 };

export const START: Pose = {
  p: [-2.05, 0.44, 5.75], t: [0.02, 0.4, 0], fov: 18.5, shift: 0,
  ...PAPER, studio: 1, lamp: 1.2, shadow: 0.85,
};

export const KEYS: Key[] = [
  { scene: "xray", at: 0, pose: {} },
  { scene: "xray", at: 0.42, pose: { p: [-1.7, 0.42, 5.3], t: [0, 0.4, 0] } },
  { scene: "xray", at: 1, pose: { fov: 21, p: [-3.0, 0.72, 4.4], t: [-0.35, 0.28, 0], ...INK, studio: 0.8, lamp: 1.6, shadow: 0.5 } },

  { scene: "carve", at: 0.22, pose: { p: [-3.3, 0.85, 3.7], t: [-0.5, 0.26, 0] } },
  { scene: "carve", at: 0.55, pose: { p: [-1.6, 0.95, 4.2], t: [0.05, 0.26, 0] } },
  { scene: "carve", at: 0.86, pose: { p: [1.9, 0.9, 4.1], t: [0.2, 0.3, 0] } },
  { scene: "carve", at: 1, pose: { p: [-1.2, 0.7, 4.9], t: [0, 0.32, 0], ...TEAL, studio: 0.95, lamp: 1.5, shadow: 0.6 } },

  { scene: "apart", at: 0.06, pose: { p: [-2.4, 1.5, 5.4], t: [0, 0.4, 0], ...TEAL, studio: 1.05, lamp: 1.15, shadow: 0.35 } },
  { scene: "apart", at: 0.2, pose: { p: [-3.45, 1.95, 5.9], t: [0, 0.36, 0.05], fov: 25 } },
  { scene: "apart", at: 0.27, pose: { p: [-3.45, 1.95, 5.9], t: [0, 0.36, 0.05], fov: 25 } },
  { scene: "apart", at: 0.36, pose: { p: [-3.35, 0.98, 2.35], t: [-1.72, 0.42, 0], fov: 22, shift: 0.2 } },
  { scene: "apart", at: 0.42, pose: { p: [-3.2, 0.92, 2.5], t: [-1.72, 0.42, 0], shift: 0.2 } },
  { scene: "apart", at: 0.5, pose: { p: [0.9, 0.66, 2.9], t: [-0.66, 0.5, 0.95], shift: 0.2 } },
  { scene: "apart", at: 0.56, pose: { p: [0.75, 0.68, 3.0], t: [-0.66, 0.5, 0.95], shift: 0.2 } },
  { scene: "apart", at: 0.64, pose: { p: [-1.9, 1.75, 2.1], t: [-0.2, 1.17, 0], shift: 0.2 } },
  { scene: "apart", at: 0.69, pose: { p: [-1.7, 1.72, 2.25], t: [-0.2, 1.17, 0], shift: 0.2 } },
  { scene: "apart", at: 0.76, pose: { p: [0.5, 0.36, 1.35], t: [-0.05, 0.05, 0], fov: 14, lamp: 2.4, studio: 1.7, shift: -0.2 } },
  { scene: "apart", at: 0.81, pose: { p: [0.42, 0.4, 1.4], t: [-0.05, 0.05, 0], shift: -0.2 } },
  { scene: "apart", at: 0.89, pose: { p: [3.0, 1.75, 2.7], t: [1.64, 1.26, 0], fov: 17, lamp: 1.1, studio: 1.05, shift: 0.2 } },
  { scene: "apart", at: 0.94, pose: { p: [2.85, 1.72, 2.85], t: [1.64, 1.26, 0], shift: 0.2 } },

  { scene: "snap", at: 0.12, pose: { p: [-3.6, 1.9, 6.6], t: [0, 0.55, 0], fov: 25, shift: 0 } },
  { scene: "snap", at: 0.55, pose: { p: [-2.7, 0.95, 4.7], t: [0, 0.08, 0], fov: 23, ...TEAL, glow: "#0b6d78", studio: 0.9, lamp: 1.4, shadow: 0.7 } },
  { scene: "snap", at: 1, pose: { p: [-3.0, 0.62, 4.4], t: [0.25, 0.32, 0], ...DEEP, studio: 0.5, lamp: 0.9, shadow: 0.8 } },

  { scene: "wind", at: 0.35, pose: { p: [-3.2, 0.72, 4.5], t: [0.35, 0.34, 0], fov: 25 } },
  { scene: "wind", at: 0.68, pose: { p: [-0.6, 1.5, 5.0], t: [0.5, 0.3, 0] } },
  { scene: "wind", at: 0.86, pose: { p: [0.9, 1.2, 4.6], t: [0.3, 0.3, 0], ...DEEP } },
  { scene: "wind", at: 1, pose: { p: [2.7, 0.6, 3.4], t: [0.0, 0.3, 0], ...DAWN, studio: 0.95, lamp: 0.8, shadow: 0.9 } },

  { scene: "launch", at: 0.16, pose: { p: [3.1, 0.62, 2.35], t: [-0.6, 0.24, 0], fov: 30 } },
  { scene: "launch", at: 0.8, pose: { p: [2.3, 0.42, 2.7], t: [-0.8, 0.26, 0], fov: 38 } },
  { scene: "launch", at: 1, pose: { p: [-1.9, 0.7, 4.7], t: [0, 0.26, 0], fov: 23 } },

  { scene: "size", at: 0.16, pose: { ...PAPER, p: [-1.5, 1.6, 5.2], t: [0, 0.2, 0], fov: 24, lamp: 1.2 } },
  { scene: "size", at: 0.46, pose: { p: [-1.0, 5.0, 5.2], t: [0.1, 0, 0.35], fov: 27, studio: 1.1 } },
  { scene: "size", at: 1, pose: { p: [-0.6, 6.6, 5.4], t: [0.1, 0, 0.5], fov: 28 } },

  { scene: "partners", at: 0, pose: { p: [0.6, 0.55, 4.3], t: [0.05, 0.3, 0], fov: 25, shift: 0.2, ...TEAL, studio: 1.05, lamp: 1.5, shadow: 0.7 } },
  { scene: "partners", at: 0.6, pose: { p: [0.9, 0.62, 4.0], t: [0.1, 0.3, 0], shift: 0.2 } },
  { scene: "end", at: 0.15, pose: { p: [-1.9, 0.44, 5.75], t: [0.02, 0.4, 0], fov: 18.5, shift: 0, ...PAPER, studio: 1, lamp: 1.2, shadow: 0.85 } },
  { scene: "end", at: 1, pose: { p: [-2.05, 0.44, 5.6], t: [0, 0.46, 0] } },
];
