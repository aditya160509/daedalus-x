import * as THREE from "three/webgpu";
import { positionLocal, vec3 } from "three/tsl";
import { carMaterial } from "../carLook";
import { partKind } from "../partKind";
import type { Softbox } from "../studioLight";

export const STUDIO_BACKGROUND = "#0c0d0f";
export const ENGINEERING_BACKGROUND = "#101011";

/** A car studio: two long strips that draw highlights down the body, a soft roof and cool sides. */
export const STUDIO_BOXES: readonly Softbox[] = [
  { position: [0, 3, 0.9], size: [7, 0.35], intensity: 7 },
  { position: [0, 3, -0.9], size: [7, 0.35], intensity: 7 },
  { position: [0, 3.2, 0.01], size: [8, 5], intensity: 1.1, color: "#e9f0fa" },
  { position: [-4, 1, 0], size: [4, 1.2], intensity: 2.2, color: "#cfe2ff" },
  { position: [4, 1, 0.8], size: [3, 1.2], intensity: 1.8, color: "#fff1e0" },
  { position: [0, 0.7, 4], size: [6, 0.5], intensity: 1.6 },
  { position: [0, 0.9, -4], size: [6, 0.5], intensity: 2.4, color: "#a9ccff" },
];

const ENGINEERING_COLOURS: Record<string, string> = {
  body: "#8b949e",
  front_wing: "#5b8cff",
  rear_wing: "#b18cff",
  wheels: "#6b7280",
  cartridge: "#f5a524",
};

export type ViewMode = "studio" | "engineering";

/** One material per mesh. The loaded model stands y up; the shared car look works in z up. */
export function partMaterial(mesh: THREE.Mesh, mode: ViewMode): THREE.Material {
  const name = String(mesh.userData.name ?? mesh.name);
  if (mode === "engineering")
    return new THREE.MeshStandardNodeMaterial({
      color: ENGINEERING_COLOURS[name.split("/")[0]] ?? "#9ca3af",
      roughness: 0.62,
      metalness: 0.08,
    });
  const kind = partKind(name);
  const upright = vec3(positionLocal.x, positionLocal.z.negate(), positionLocal.y);
  if (kind !== "tyre") return carMaterial(kind, undefined, upright);
  mesh.geometry.computeBoundingBox();
  const box = mesh.geometry.boundingBox ?? new THREE.Box3();
  const hub = box.getCenter(new THREE.Vector3());
  const radius = Math.max(1e-4, (box.max.y - box.min.y) / 2);
  return carMaterial(kind, radius, upright.sub(vec3(hub.x, -hub.z, hub.y)));
}
