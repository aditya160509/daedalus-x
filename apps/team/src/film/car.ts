import * as THREE from "three/webgpu";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { inkMaterial, lookOf, material } from "./looks";

/** Half the car's length: the model is centred on the stage. */
export const MIDDLE = 1.0215;
export const WHEEL = 0.1415;

interface Part {
  name: string;
  home: THREE.Vector3;
  away: THREE.Vector3;
  laid: THREE.Vector3;
  turn: THREE.Quaternion;
  /** When it leaves, 0 to 0.4. Outside parts go first: a part moves only once nothing holds it. */
  delay: number;
  meshes: THREE.Object3D[];
}

/** Where each part comes to rest on the floor: x, z, and how it lies (1 on its face, 2 along the car). */
const SPOTS: Record<string, [number, number, number]> = {
  body: [-0.08, -0.36, 0], nose: [-1.42, -0.36, 0], rearwing: [1.24, -0.36, 0], halo: [-0.52, 0.3, 0],
  wheel_front_left: [-1.58, 0.36, 1], wheel_front_right: [-1.2, 0.36, 1], wheel_rear_left: [1.2, 0.36, 1], wheel_rear_right: [1.58, 0.36, 1],
  axle_front: [0.13, 0.17, 2], axle_rear: [0.13, 0.27, 2], tube_front: [0.07, 0.38, 2], tube_rear: [0.07, 0.49, 2],
  ballast: [0.72, 0.2, 0], tether_front: [0.63, 0.44, 0], tether_rear: [0.8, 0.44, 0],
};
for (let i = 0; i < 8; i++) SPOTS[`bearing_${i + 1}`] = [-0.29 + i * 0.106, 0.68, 1];

function leaves(name: string, c: THREE.Vector3): [THREE.Vector3, number] {
  const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
  const side = Math.sign(c.z) || 1;
  const end = c.x < 0 ? -0.12 : 0.16;
  if (name.startsWith("wheel")) return [v(end, 0, side * 0.85), 0];
  if (name === "nose") return [v(-0.95, 0.02, 0), 0.06];
  if (name === "rearwing") return [v(0.72, 0.42, 0), 0.1];
  if (name === "halo") return [v(-0.05, 0.55, 0), 0.14];
  if (name.startsWith("bearing"))
    return Math.abs(c.z) > 0.25 ? [v(end, 0, side * 0.6), 0.05] : [v(end, 0, side * 0.3), 0.18];
  if (name.startsWith("axle")) return [v(end, -0.4, 0), 0.22];
  if (name.startsWith("tube")) return [v(end, -0.23, 0), 0.27];
  if (name.startsWith("tether")) return [v(c.x < 0 ? -0.2 : 0.25, -0.31, 0), 0.32];
  if (name === "ballast") return [v(0, -0.42, 0), 0.36];
  return [v(0, 0, 0), 0];
}

/** The packed file stores small whole numbers; the materials need true sizes and the baked shade. */
function unpack(from: THREE.BufferGeometry): THREE.BufferGeometry {
  const to = new THREE.BufferGeometry();
  const count = from.getAttribute("position").count;
  for (const name of ["position", "normal"]) {
    const a = from.getAttribute(name);
    const values = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) values.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3);
    to.setAttribute(name, new THREE.BufferAttribute(values, 3));
  }
  const baked = from.getAttribute("color");
  const ao = new Float32Array(count).fill(1);
  if (baked) for (let i = 0; i < count; i++) ao[i] = baked.getX(i);
  to.setAttribute("ao", new THREE.BufferAttribute(ao, 1));
  to.setIndex(from.getIndex());
  return to;
}

const settle = (x: number) => 1 - (1 - x) ** 3;
const inout = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const clamp = THREE.MathUtils.clamp;

export class Car {
  /** The painted car and its inside view share every movement. */
  readonly solid = new THREE.Group();
  readonly ink = new THREE.Group();
  readonly parts = new Map<string, Part>();
  private roll = new THREE.Quaternion();
  private axis = new THREE.Vector3(0, 0, 1);
  private q = new THREE.Quaternion();

  static async load(url: string, manager: THREE.LoadingManager): Promise<Car> {
    const loader = new GLTFLoader(manager);
    loader.setMeshoptDecoder(MeshoptDecoder);
    const file = await loader.loadAsync(url);
    const car = new Car();
    file.scene.updateMatrixWorld(true);
    file.scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const name = (o.name || o.parent?.name || "").replace(/_\d+$/, (m: string) => (o.name.startsWith("bearing") ? m : ""));
      const home = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld);
      const centre = new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3());
      const inner = o.matrixWorld.clone().setPosition(home.clone().sub(centre));
      const geometry = unpack(o.geometry).applyMatrix4(inner);
      centre.x -= MIDDLE;
      const look = lookOf(name);
      const solidPart = ["steel", "tungsten"].includes(look);
      const meshes = [car.solid, car.ink].map((group, i) => {
        const holder = new THREE.Group();
        const mesh = new THREE.Mesh(geometry, i ? inkMaterial(solidPart) : material(look));
        mesh.name = name;
        mesh.castShadow = mesh.receiveShadow = !i;
        holder.add(mesh);
        holder.position.copy(centre);
        group.add(holder);
        return holder;
      });
      const [away, delay] = leaves(name, centre);
      const [x, z, way] = SPOTS[name];
      const turn = new THREE.Quaternion().setFromEuler(new THREE.Euler(way === 1 ? -Math.PI / 2 : 0, way === 2 ? Math.PI / 2 : 0, 0));
      // Every part rests on its own lowest point.
      const low = new THREE.Box3().setFromBufferAttribute(
        geometry.clone().applyQuaternion(turn).getAttribute("position") as THREE.BufferAttribute,
      ).min.y;
      car.parts.set(name, { name, home: centre, away, laid: new THREE.Vector3(x, -low + 0.001, z), turn, delay, meshes });
    });
    return car;
  }

  /**
   * `apart` 0 to 1 pulls the car open; `laid` 0 to 1 then lowers every part to its place on the floor,
   * from the outside in. `raise` is how high the open car floats; `distance` turns the wheels.
   */
  arrange(apart: number, laid: number, raise: number, distance: number): void {
    this.roll.setFromAxisAngle(this.axis, distance / WHEEL);
    for (const part of this.parts.values()) {
      const t = settle(clamp(apart * 1.4 - part.delay, 0, 1));
      const l = inout(clamp(laid * 1.5 - part.delay * 1.25, 0, 1));
      this.q.identity();
      if (part.name.startsWith("wheel")) this.q.copy(this.roll);
      this.q.slerp(part.turn, l);
      for (const m of part.meshes) {
        m.position.copy(part.home).addScaledVector(part.away, t);
        m.position.y += raise;
        m.position.lerp(part.laid, l);
        m.quaternion.copy(this.q);
      }
    }
  }

  /** Where a part is now, in the world. */
  at(name: string, out: THREE.Vector3): THREE.Vector3 {
    const part = this.parts.get(name);
    return part ? part.meshes[0].getWorldPosition(out) : out.set(0, 0, 0);
  }
}
