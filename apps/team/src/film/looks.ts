import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";

/** TSL builds shader graphs at run time; their static types add noise and no safety here. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Node = any;

const {
  abs, atan, attribute, float, floor, hash, length, max, mix, normalize, normalView, positionLocal, positionViewDirection,
  smoothstep, uniform, vec3,
} = TSL as Record<string, Node>;

export const COLOR = { orange: "#ff5a00", white: "#ffffff", ink: "#0d0d0d" };

/** 1 while the car is whole; its baked shade lifts as the parts leave each other. */
export const whole: Node = uniform(1);
/** 0 to 1: smears everything that turns, as a camera would. */
export const spin: Node = uniform(0);

export type Look = "satin" | "halo" | "tyre" | "steel" | "tungsten" | "nylon";

export function lookOf(name: string): Look {
  if (name === "halo") return "halo";
  if (name === "ballast") return "tungsten";
  if (name.startsWith("wheel")) return "tyre";
  if (name.startsWith("bearing") || name.startsWith("axle")) return "steel";
  if (name.startsWith("tube") || name.startsWith("tether")) return "nylon";
  return "satin";
}

const speck = (scale: number): Node => {
  const cell = floor(positionLocal.mul(scale));
  return hash(cell.x.mul(157).add(cell.y.mul(113)).add(cell.z.mul(271)));
};

function make(look: Look): THREE.MeshPhysicalNodeMaterial {
  const m = new THREE.MeshPhysicalNodeMaterial();
  const n: Node = m;
  switch (look) {
    case "satin":
      // A satin black: the base is nearly nothing, so its shape is drawn only by the soft lights in it.
      m.color.set("#050505");
      n.roughnessNode = mix(float(0.42), float(0.48), speck(900));
      m.specularIntensity = 0.45;
      m.clearcoat = 0.9;
      m.clearcoatRoughness = 0.13;
      break;
    case "halo":
      m.color.set("#050505");
      m.specularIntensity = 0.5;
      m.roughness = 0.5;
      m.clearcoat = 0.3;
      m.clearcoatRoughness = 0.3;
      break;
    case "steel":
      m.color.set("#dcdddf");
      m.metalness = 0.6;
      m.roughness = 0.24;
      break;
    case "tungsten":
      m.color.set("#a4a6aa");
      m.metalness = 0.6;
      n.roughnessNode = mix(float(0.34), float(0.44), speck(700));
      break;
    case "nylon":
      m.color.set("#e4e3df");
      m.roughness = 0.62;
      break;
    case "tyre": {
      const r = length(positionLocal.xy).div(0.1415);
      const face = smoothstep(0.045, 0.055, abs(positionLocal.z));
      const ring = (a: number, b: number): Node => smoothstep(a - 0.006, a + 0.006, r).mul(smoothstep(b + 0.006, b - 0.006, r));
      // A plain turned cover, as on the real wheel, with one orange paint mark so that you can see it roll.
      const angle = atan(positionLocal.y, positionLocal.x);
      const tick = smoothstep(0.075, 0.06, abs(angle.sub(0.9)).mul(r)).mul(ring(0.44, 0.64)).mul(float(1).sub(spin));
      const cover = smoothstep(0.69, 0.68, r);
      n.colorNode = mix(vec3(0.007), mix(vec3(0.7, 0.7, 0.7), vec3(1, 0.1, 0), tick), cover.mul(face));
      const metal = cover.mul(face).mul(float(1).sub(tick));
      n.metalnessNode = metal.mul(0.35);
      n.roughnessNode = mix(mix(float(0.62), float(0.74), speck(600)), float(0.3), metal);
      break;
    }
  }
  const seen: Node = attribute("ao", "float");
  n.aoNode = mix(float(1), seen.pow(1.2).mul(0.92).add(0.08), whole.mul(0.85).add(0.15));
  void max;
  return m;
}

const made = new Map<Look, THREE.MeshPhysicalNodeMaterial>();
export function material(look: Look): THREE.MeshPhysicalNodeMaterial {
  let m = made.get(look);
  if (!m) made.set(look, (m = make(look)));
  return m;
}

/** The inside view, drawn like an engraving: dark where a surface turns away, solid where it carries load. */
export function inkMaterial(solid: boolean): THREE.MeshBasicNodeMaterial {
  const m = new THREE.MeshBasicNodeMaterial({ transparent: !solid, depthWrite: solid });
  const n: Node = m;
  const facing = abs(normalize(normalView).dot(positionViewDirection));
  if (solid) {
    n.colorNode = mix(vec3(0.9, 0.07, 0), vec3(1, 0.32, 0.08), smoothstep(0.15, 1, facing));
  } else {
    m.side = THREE.DoubleSide;
    n.colorNode = vec3(0.004);
    n.opacityNode = facing.oneMinus().pow(3.2).mul(0.78).add(0.03);
  }
  return m;
}
