import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import * as THREE from "three/webgpu";
import { carMaterial } from "./carLook";
import { type PartKind, partKind } from "./partKind";
import { smoothNormals } from "./smoothNormals";

export interface CadCar {
  /** Engineering metres: nose at x = 0, x towards the tail, y centred, z up from the track. */
  object: THREE.Group;
  length: number;
  /** Height of the gas cartridge above the track. */
  nozzleHeight: number;
  /** Roll every wheel by the distance driven, in metres. */
  roll: (metres: number) => void;
  dispose: () => void;
}

const GROUPS = ["body", "front_wing", "rear_wing", "wheels", "cartridge"] as const;
type CarGroup = (typeof GROUPS)[number];

/** The imported CAD, smoothed and painted, with wheels that turn about their own axles. */
export async function loadCadCar(
  url: string,
  look: (kind: PartKind, radius?: number) => THREE.Material = carMaterial,
): Promise<CadCar> {
  const gltf = await new GLTFLoader().loadAsync(url);
  const object = new THREE.Group();
  const materials = new Map<string, THREE.Material>();
  const wheels: { pivot: THREE.Group; radius: number }[] = [];
  gltf.scene.updateMatrixWorld(true);
  const byGroup = new Map<CarGroup, THREE.Mesh[]>();
  const parts: THREE.Mesh[] = [];
  gltf.scene.traverse((node) => {
    if (node instanceof THREE.Mesh) parts.push(node);
  });
  for (const part of parts) {
    // three strips "/" from names; the exporter's own "group/part" name survives in userData.
    const name = String(part.userData.name ?? part.parent?.userData.name ?? part.name);
    const group = GROUPS.find((candidate) => name.startsWith(`${candidate}/`)) ?? "body";
    const kind = partKind(name);
    const source = new THREE.BufferGeometry();
    source.setAttribute("position", part.geometry.getAttribute("position"));
    source.setIndex(part.geometry.getIndex());
    const flat = source.index ? source.toNonIndexed() : source;
    flat.applyMatrix4(part.matrixWorld);
    const geometry = smoothNormals(flat, group === "wheels" ? 0.7 : 0.55);
    part.geometry.dispose();
    geometry.computeBoundingBox();
    const box = geometry.boundingBox!;
    const radius = kind === "tyre" ? (box.max.z - box.min.z) / 2 : undefined;
    const key = `${kind}${radius?.toFixed(5) ?? ""}`;
    const material = materials.get(key) ?? look(kind, radius);
    materials.set(key, material);
    const mesh = new THREE.Mesh(geometry, material);
    byGroup.set(group, [...(byGroup.get(group) ?? []), mesh]);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    if (radius) {
      const centre = box.getCenter(new THREE.Vector3());
      const pivot = new THREE.Group();
      pivot.position.copy(centre);
      geometry.translate(-centre.x, -centre.y, -centre.z);
      pivot.add(mesh);
      object.add(pivot);
      wheels.push({ pivot, radius });
    } else object.add(mesh);
  }
  // Some files point the other way; the wings say which end is the front.
  const middle = (group: CarGroup) => {
    const box = new THREE.Box3();
    for (const mesh of byGroup.get(group) ?? []) box.expandByObject(mesh);
    return box.isEmpty() ? null : box.getCenter(new THREE.Vector3());
  };
  const [front, rear, gas] = [middle("front_wing"), middle("rear_wing"), middle("cartridge")];
  const inner = new THREE.Group();
  inner.add(...object.children);
  if (front && rear && front.x > rear.x) inner.rotation.z = Math.PI;
  object.add(inner);
  let bounds = new THREE.Box3().setFromObject(object);
  inner.position.set(-bounds.min.x, -(bounds.min.y + bounds.max.y) / 2, -bounds.min.z);
  bounds = new THREE.Box3().setFromObject(object);
  return {
    object,
    length: bounds.max.x,
    nozzleHeight: gas?.z ?? 0.028,
    roll(metres) {
      // Driving towards the nose (-x) turns the top of the wheel towards the nose.
      for (const wheel of wheels) wheel.pivot.rotation.y = -metres / wheel.radius;
    },
    dispose() {
      object.traverse((node) => {
        if (node instanceof THREE.Mesh) node.geometry.dispose();
      });
      for (const material of materials.values()) material.dispose();
    },
  };
}
