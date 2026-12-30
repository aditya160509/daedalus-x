import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";

/** TSL builds shader graphs at run time; their static types add noise and no safety here. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Node = any;

const {
  abs, atan, attribute, float, floor, hash, length, max, mix, mx_noise_float, normalize, normalView, positionLocal, positionViewDirection, positionWorld,
  smoothstep, uniform, vec3,
} = TSL as Record<string, Node>;

export const COLOR = { black: "#0b0a09", gold: "#dba95a", white: "#ffffff", ink: "#0d0d0d" };

/** 1 while the car is whole; its baked shade lifts as the parts leave each other. */
export const whole: Node = uniform(1);
/** 0 to 1: smears everything that turns, as a camera would. */
export const spin: Node = uniform(0);

/** Where a hand is felt on the car, and how much of the real pressure shows there. */
export const touch: Node = uniform(new THREE.Vector4(0, -9, 0, 0));
/** 1 while the inside is drawn on the dark floor. */
export const night: Node = uniform(1);
let pressure: Node = null;

/** The pressure of the solved run around the car, from tools/pressure.py. */
export function setPressure(file: ArrayBuffer): void {
  const t = new THREE.Data3DTexture(new Uint8Array(file), 60, 22, 32);
  t.format = THREE.RedFormat;
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  pressure = t;
}

export type Look = "gold" | "halo" | "tyre" | "steel" | "tungsten" | "nylon";

export function lookOf(name: string): Look {
  if (name === "halo") return "halo";
  if (name === "ballast") return "tungsten";
  if (name.startsWith("wheel")) return "tyre";
  if (name.startsWith("bearing") || name.startsWith("axle")) return "steel";
  if (name.startsWith("tube") || name.startsWith("tether")) return "nylon";
  return "gold";
}

const speck = (scale: number): Node => {
  const cell = floor(positionLocal.mul(scale));
  return hash(cell.x.mul(157).add(cell.y.mul(113)).add(cell.z.mul(271)));
};

function make(look: Look): THREE.MeshPhysicalNodeMaterial {
  const m = new THREE.MeshPhysicalNodeMaterial();
  const n: Node = m;
  switch (look) {
    case "gold": {
      // Metal in a dark room: warmer than a ring, with leaf that is not equally polished everywhere.
      const leaf = mx_noise_float(positionLocal.mul(5)).mul(0.5).add(0.5);
      // Grain only as fine as the screen can show, or it would crawl.
      const flake = mx_noise_float(positionLocal.mul(95)).mul(smoothstep(0.02, 0.004, (TSL.fwidth as Node)(positionLocal.x).add((TSL.fwidth as Node)(positionLocal.y))));
      n.colorNode = mix(vec3(0.98, 0.58, 0.2), vec3(1, 0.64, 0.25), leaf);
      m.metalness = 1;
      n.roughnessNode = mix(float(0.185), float(0.205), leaf).add(flake.mul(0.012));
      m.clearcoat = 0.4;
      m.clearcoatRoughness = 0.06;
      if (pressure) {
        // Our own solved pressure: white hot where the air is stopped, deep red where it pulls.
        const at = positionWorld.div(10).add(vec3(0.10215, 0, 0));
        const cp = (TSL.texture3D as Node)(pressure, vec3(at.x.add(0.02).div(0.24), at.y.div(0.066), at.z.add(0.048).div(0.096)), 0).r.mul(2.2).sub(1.2);
        const near = smoothstep(0.55, 0.05, positionWorld.sub(touch.xyz).length()).mul(touch.w);
        const push = smoothstep(0.05, 0.85, cp);
        const pull = smoothstep(-0.05, -0.55, cp);
        const line = smoothstep(0.86, 1, (TSL.sin as Node)(cp.mul(62)).mul(0.5).add(0.5));
        n.emissiveNode = vec3(2.6, 2.2, 1.7).mul(push).add(vec3(1.5, 0.1, 0.015).mul(pull)).add(vec3(0.5, 0.32, 0.14).mul(line)).mul(near);
      }
      break;
    }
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
      n.colorNode = mix(vec3(0.014), mix(vec3(0.11, 0.105, 0.1), vec3(1, 0.6, 0.2), tick), cover.mul(face));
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
    n.colorNode = mix(vec3(0.5, 0.25, 0.04), vec3(0.95, 0.6, 0.22), smoothstep(0.15, 1, facing));
  } else {
    m.side = THREE.DoubleSide;
    n.colorNode = mix(vec3(0.004), vec3(0.85, 0.6, 0.32), night);
    n.opacityNode = facing.oneMinus().pow(3.2).mul(0.78).add(0.03);
  }
  return m;
}
