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
  /** When it leaves, 0 to 0.4. Outside parts go first: a part moves only once nothing holds it. */
  delay: number;
  meshes: THREE.Object3D[];
}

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

function unpack(from: THREE.BufferGeometry): THREE.BufferGeometry {
  const to = new THREE.BufferGeometry();
  for (const name of ["position", "normal"]) {
    const a = from.getAttribute(name);
    const values = new Float32Array(a.count * 3);
    for (let i = 0; i < a.count; i++) values.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3);
    to.setAttribute(name, new THREE.BufferAttribute(values, 3));
  }
  // Light baked in Blender: how much of the studio each point can see.
  const baked = from.getAttribute("color");
  const count = from.getAttribute("position").count;
  const ao = new Float32Array(count).fill(1);
  if (baked) for (let i = 0; i < count; i++) ao[i] = baked.getX(i);
  to.setAttribute("ao", new THREE.BufferAttribute(ao, 1));
  to.setIndex(from.getIndex());
  return to;
}

const settle = (x: number) => 1 - (1 - x) ** 3;

export class Car {
  /** The painted car and its inside view share every movement. */
  readonly solid = new THREE.Group();
  readonly ink = new THREE.Group();
  readonly parts = new Map<string, Part>();
  private rolling = 0;

  static async load(url: string, manager: THREE.LoadingManager): Promise<Car> {
    const loader = new GLTFLoader(manager);
    loader.setMeshoptDecoder(MeshoptDecoder);
    const file = await loader.loadAsync(url);
    const car = new Car();
    file.scene.updateMatrixWorld(true);
    file.scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      // Packing moves scale into the node; take it with the mesh so parts keep their true size.
      const name = (o.name || o.parent?.name || "").replace(/_\d+$/, (m) => (o.name.startsWith("bearing") ? m : ""));
      const home = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld);
      const box = new THREE.Box3().setFromObject(o);
      const centre = box.getCenter(new THREE.Vector3());
      const inner = o.matrixWorld.clone().setPosition(home.clone().sub(centre));
      // The packed file stores small whole numbers; the materials need true sizes.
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
      car.parts.set(name, { name, home: centre, away, delay, meshes });
    });
    return car;
  }

  /** 0 is assembled, 1 fully apart. */
  explode(amount: number): void {
    for (const part of this.parts.values()) {
      const t = settle(THREE.MathUtils.clamp(amount * 1.4 - part.delay, 0, 1));
      for (const m of part.meshes) m.position.copy(part.home).addScaledVector(part.away, t);
    }
  }

  /** Turns the wheels for a distance in stage units; the car drives towards -x. */
  roll(distance: number): void {
    const angle = distance / WHEEL;
    if (angle === this.rolling) return;
    this.rolling = angle;
    for (const [name, part] of this.parts)
      if (name.startsWith("wheel")) for (const m of part.meshes) m.rotation.z = angle;
  }

  /** Where a part is now, in the world. */
  at(name: string, out: THREE.Vector3): THREE.Vector3 {
    const part = this.parts.get(name);
    return part ? part.meshes[0].getWorldPosition(out) : out.set(0, 0, 0);
  }
}
