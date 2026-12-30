import * as THREE from "three/webgpu";
import {
  abs, atan, attribute, float, floor, fract, hash, length, max, mix, normalize, normalView, positionLocal,
  positionViewDirection, positionWorld, smoothstep, uniform, vec3,
} from "three/tsl";

/** TSL builds shader graphs at run time; their static types add noise and no safety here. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Node = any;

export const PAINT = { teal: "#0a8391", orange: "#f26a12", ink: "#0c2529", paper: "#e9e9e4", bone: "#f7f4ec" };

/** World x of the cut in the carving scene. The car exists on the nose side of it. */
export const cut: Node = uniform(99);
/** 1 while the car is whole; its baked shade lifts as the parts leave each other. */
export const whole: Node = uniform(1);
/** 0 to 1: smears everything that turns, as a camera would. */
export const spin: Node = uniform(0);

export type Look = "paint" | "wing" | "halo" | "tyre" | "steel" | "tungsten" | "nylon";

export function lookOf(name: string): Look {
  if (name === "nose" || name === "rearwing") return "wing";
  if (name === "halo") return "halo";
  if (name === "ballast") return "tungsten";
  if (name.startsWith("wheel")) return "tyre";
  if (name.startsWith("bearing") || name.startsWith("axle")) return "steel";
  if (name.startsWith("tube") || name.startsWith("tether")) return "nylon";
  return "paint";
}

const speck = (scale: number): Node => {
  const cell = floor(positionLocal.mul(scale));
  return hash(cell.x.mul(157).add(cell.y.mul(113)).add(cell.z.mul(271)));
};

function make(look: Look): THREE.MeshPhysicalNodeMaterial {
  const m = new THREE.MeshPhysicalNodeMaterial();
  const n: Node = m;
  switch (look) {
    case "paint": {
      // Fine flakes bend the base coat only. The clear coat on top stays a perfect mirror.
      const flake = speck(1100);
      // The livery: the tail runs into deep ink behind two orange cuts that lean with the air.
      const d = positionLocal.x.sub(positionLocal.y.mul(0.95));
      const soft = 0.0022;
      const band = (a: number, b: number): Node => smoothstep(a - soft, a + soft, d).mul(smoothstep(b + soft, b - soft, d));
      const tail = smoothstep(0.52 - soft, 0.52 + soft, d);
      const line = max(band(0.46, 0.52), band(0.425, 0.437));
      const teal = mix(vec3(0.001, 0.12, 0.15), vec3(0.002, 0.19, 0.225), flake);
      const ink = mix(vec3(0.0015, 0.011, 0.014), vec3(0.004, 0.03, 0.036), flake);
      n.colorNode = mix(mix(teal, ink, tail), vec3(0.72, 0.085, 0.001), line);
      n.metalnessNode = mix(float(0.5), float(0.05), line);
      n.roughnessNode = mix(float(0.27), float(0.42), flake);
      m.clearcoat = 1;
      m.clearcoatRoughness = 0.035;
      break;
    }
    case "wing":
      n.colorNode = mix(vec3(0.6, 0.068, 0.001), vec3(0.68, 0.085, 0.002), speck(700));
      m.roughness = 0.44;
      m.clearcoat = 0.35;
      m.clearcoatRoughness = 0.3;
      break;
    case "halo":
      m.color.set("#0b0c0d");
      m.roughness = 0.32;
      m.clearcoat = 0.6;
      m.clearcoatRoughness = 0.12;
      break;
    case "steel":
      m.color.set("#c9ced3");
      m.metalness = 1;
      m.roughness = 0.2;
      break;
    case "tungsten":
      m.color.set("#6c6f77");
      m.metalness = 1;
      n.roughnessNode = mix(float(0.28), float(0.5), speck(900));
      break;
    case "nylon":
      n.colorNode = mix(vec3(0.52, 0.52, 0.49), vec3(0.66, 0.66, 0.62), speck(700));
      m.roughness = 0.66;
      break;
    case "tyre": {
      // Rubber, an orange line on the sidewall, a machined rim and five blades that show the roll.
      const r = length(positionLocal.xy).div(0.1415);
      const face = smoothstep(0.045, 0.055, abs(positionLocal.z));
      const rim = smoothstep(0.665, 0.675, r).mul(smoothstep(0.725, 0.715, r));
      const line = smoothstep(0.83, 0.838, r).mul(smoothstep(0.868, 0.86, r));
      const inside = smoothstep(0.68, 0.67, r);
      const turn = fract(atan(positionLocal.y, positionLocal.x).div(Math.PI * 2).mul(5).add(r.mul(0.28)));
      const blade = smoothstep(0.2, 0.235, abs(turn.sub(0.5))).oneMinus();
      const spokes = max(mix(blade, float(0.42), spin), smoothstep(0.3, 0.29, r));
      const rubber = mix(vec3(0.013), vec3(0.022), speck(600));
      const cover = mix(vec3(0.006), vec3(0.34, 0.36, 0.38), spokes);
      let color: Node = mix(rubber, vec3(0.92, 0.2, 0.01), line.mul(face));
      color = mix(color, cover, inside.mul(face));
      color = mix(color, vec3(0.72, 0.75, 0.78), rim.mul(face));
      n.colorNode = color;
      const metal = max(rim, inside.mul(spokes)).mul(face);
      n.metalnessNode = metal;
      n.roughnessNode = mix(float(0.74), float(0.26), metal);
      break;
    }
  }
  const seen: Node = attribute("ao", "float");
  n.aoNode = mix(float(1), seen.pow(1.25).mul(0.94).add(0.06), whole.mul(0.72).add(0.28));
  n.maskNode = positionWorld.x.lessThan(cut);
  return m;
}

const made = new Map<Look, THREE.MeshPhysicalNodeMaterial>();
export function material(look: Look): THREE.MeshPhysicalNodeMaterial {
  let m = made.get(look);
  if (!m) made.set(look, (m = make(look)));
  return m;
}

/** The inside view: glass edges for the shell, solid light for what carries the load. */
export function inkMaterial(solid: boolean): THREE.MeshBasicNodeMaterial {
  const m = new THREE.MeshBasicNodeMaterial({ transparent: !solid, depthWrite: solid });
  const n: Node = m;
  const facing = abs(normalize(normalView).dot(positionViewDirection));
  if (solid) {
    n.colorNode = mix(vec3(1, 0.98, 0.92), vec3(0.16, 0.05, 0.02), smoothstep(0.1, 1, facing).mul(0.75));
  } else {
    m.side = THREE.DoubleSide;
    n.colorNode = vec3(1, 0.965, 0.89);
    n.opacityNode = facing.oneMinus().pow(2.6).mul(0.85).add(0.035);
  }
  return m;
}
