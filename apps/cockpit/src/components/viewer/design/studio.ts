import * as THREE from "three";
import { partKind, TEAM_PAINT } from "@/scene/partKind";

export const TURNTABLE_DEG_PER_S = 6;
export const SNAPSHOT_SCALE = 2;

export const STUDIO_BACKGROUND = "#0c0d0f";
export const ENGINEERING_BACKGROUND = "#101011";

export interface LightformerSpec {
  form: "rect" | "circle" | "ring";
  intensity: number;
  position: [number, number, number];
  rotation: [number, number, number];
  scale: [number, number, number];
  colour: string;
}

/** A car studio: two long strips that draw highlights down the body, a soft roof and cool sides. */
export const STUDIO_LIGHTFORMERS: readonly LightformerSpec[] = [
  {
    form: "rect",
    intensity: 7,
    position: [0, 3, 0.9],
    rotation: [Math.PI / 2, 0, 0],
    scale: [7, 0.35, 1],
    colour: "#ffffff",
  },
  {
    form: "rect",
    intensity: 7,
    position: [0, 3, -0.9],
    rotation: [Math.PI / 2, 0, 0],
    scale: [7, 0.35, 1],
    colour: "#ffffff",
  },
  {
    form: "rect",
    intensity: 1.1,
    position: [0, 3.2, 0],
    rotation: [Math.PI / 2, 0, 0],
    scale: [8, 5, 1],
    colour: "#e9f0fa",
  },
  {
    form: "rect",
    intensity: 2.2,
    position: [-4, 1, 0],
    rotation: [0, Math.PI / 2, 0],
    scale: [4, 1.2, 1],
    colour: "#cfe2ff",
  },
  {
    form: "rect",
    intensity: 1.8,
    position: [4, 1, 0.8],
    rotation: [0, -Math.PI / 2, 0],
    scale: [3, 1.2, 1],
    colour: "#fff1e0",
  },
  {
    form: "rect",
    intensity: 1.6,
    position: [0, 0.7, 4],
    rotation: [0, Math.PI, 0],
    scale: [6, 0.5, 1],
    colour: "#ffffff",
  },
  {
    form: "rect",
    intensity: 2.4,
    position: [0, 0.9, -4],
    rotation: [0, 0, 0],
    scale: [6, 0.5, 1],
    colour: "#a9ccff",
  },
];

const ENGINEERING_COLOURS: Record<string, string> = {
  body: "#8b949e",
  front_wing: "#5b8cff",
  rear_wing: "#b18cff",
  wheels: "#6b7280",
  cartridge: "#f5a524",
  ungrouped: "#9ca3af",
};

export type MaterialMode = "studio" | "engineering";

function partGroup(name: string): string {
  const slash = name.lastIndexOf("/");
  if (slash > 0) return name.slice(0, slash);
  return "ungrouped";
}

type Shader = Parameters<THREE.Material["onBeforeCompile"]>[0];

/** Adds a look worked out from the part's own coordinates, so no image files are needed. */
function patch(
  material: THREE.MeshPhysicalMaterial,
  key: string,
  code: string,
  uniforms: Record<string, THREE.IUniform> = {},
) {
  material.onBeforeCompile = (shader: Shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vPart;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvPart = position;");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        "#include <common>\nvarying vec3 vPart;\nuniform vec3 uHub;\nuniform float uRadius;",
      )
      .replace("#include <metalnessmap_fragment>", `#include <metalnessmap_fragment>\n${code}`);
  };
  material.customProgramCacheKey = () => key;
  return material;
}

/** Twill carbon: the same weave as scene/carLook.ts. */
const CARBON = `{
  vec3 p = vPart / 0.0024;
  float u = p.x + p.y;
  float v = p.z + p.y * 0.5 + p.x * 0.35;
  float tow = step(0.5, fract(u + floor(v) * 0.5));
  float thread = abs(fract(v) - 0.5) * 2.0;
  float weave = mix(0.55, 1.0, tow) * mix(0.8, 1.0, thread);
  diffuseColor.rgb = vec3(0.022, 0.023, 0.025) * weave;
  roughnessFactor = mix(0.5, 0.32, weave);
}`;

/** Rubber, a team band, a machined rim and a carbon cover, by distance from the axle. */
const WHEEL = `{
  vec2 at = (vPart.xy - uHub.xy) / uRadius;
  float r = length(at);
  float cover = smoothstep(0.665, 0.655, r);
  float rim = smoothstep(0.645, 0.655, r) * smoothstep(0.705, 0.695, r);
  float band = smoothstep(0.815, 0.822, r) * smoothstep(0.852, 0.845, r);
  float turn = atan(at.y, at.x) / 6.2831853 * 6.0;
  float blade = smoothstep(0.1, 0.13, abs(fract(turn + r * 0.35) - 0.5));
  float spokes = blade * smoothstep(0.2, 0.23, r) * smoothstep(0.62, 0.6, r);
  vec3 tyre = mix(vec3(0.016), vec3(0.9, 0.42, 0.02), band * 0.9);
  diffuseColor.rgb = mix(mix(tyre, vec3(0.62, 0.65, 0.68), rim), mix(vec3(0.05), vec3(0.008), spokes), cover);
  metalnessFactor = max(rim, cover * 0.35);
  roughnessFactor = mix(mix(0.78, 0.22, rim), 0.34, cover);
}`;

/** One material per mesh, so a single part can be highlighted without tinting its group. */
export function createPartMaterial(
  mesh: THREE.Mesh,
  mode: MaterialMode,
): THREE.MeshStandardMaterial {
  const name = String(mesh.userData.name ?? mesh.name);
  if (mode === "engineering") {
    return new THREE.MeshStandardMaterial({
      color: ENGINEERING_COLOURS[partGroup(name)] ?? ENGINEERING_COLOURS.ungrouped,
      roughness: 0.62,
      metalness: 0.08,
    });
  }
  const coat = { clearcoat: 1, clearcoatRoughness: 0.04 };
  switch (partKind(name)) {
    case "tyre": {
      mesh.geometry.computeBoundingBox();
      const box = mesh.geometry.boundingBox!;
      return patch(new THREE.MeshPhysicalMaterial(), "wheel", WHEEL, {
        uHub: { value: box.getCenter(new THREE.Vector3()) },
        uRadius: { value: Math.max(1e-4, (box.max.y - box.min.y) / 2) },
      });
    }
    case "wing":
    case "halo":
      return patch(
        new THREE.MeshPhysicalMaterial({ ...coat, clearcoatRoughness: 0.12 }),
        "carbon",
        CARBON,
      );
    case "helmet":
      return new THREE.MeshPhysicalMaterial({ ...coat, color: "#f0f2f4", roughness: 0.22 });
    case "nylon":
      return new THREE.MeshPhysicalMaterial({ color: "#1d1f22", roughness: 0.78 });
    case "metal":
      return new THREE.MeshPhysicalMaterial({ color: "#c7ccd1", roughness: 0.24, metalness: 1 });
    case "dense":
      return new THREE.MeshPhysicalMaterial({ color: "#6d7077", roughness: 0.42, metalness: 1 });
    default:
      return new THREE.MeshPhysicalMaterial({
        ...coat,
        color: TEAM_PAINT,
        roughness: 0.34,
        metalness: 0.55,
      });
  }
}
