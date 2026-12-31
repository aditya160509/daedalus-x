import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { clamp, Drawn } from "./ink";

export const MIDDLE = 1.0215; // half the car: 100 mm of it are 1 here
export const WHEEL = 0.1415;

export interface Part { name: string; home: THREE.Vector3; away: THREE.Vector3; delay: number; drawn: Drawn }

/** Where a part goes when the car comes apart, and how late: what is held by others waits for them. */
function leaves(name: string, c: THREE.Vector3): [number, number, number, number] {
  const side = Math.sign(c.z) || 1, end = c.x < 0 ? -0.12 : 0.16;
  if (name.startsWith("wheel")) return [end, 0, side * 0.85, 0];
  if (name === "nose") return [-0.85, 0.02, 0, 0.06];
  if (name === "rearwing") return [0.62, 0.42, 0, 0.1];
  if (name === "halo") return [-0.05, 0.6, 0, 0.14];
  if (name.startsWith("bearing")) return Math.abs(c.z) > 0.25 ? [end, 0, side * 0.6, 0.05] : [end, 0, side * 0.3, 0.18];
  if (name.startsWith("axle")) return [end, -0.42, 0, 0.22];
  if (name.startsWith("tube")) return [end, -0.24, 0, 0.27];
  if (name.startsWith("tether")) return [c.x < 0 ? -0.2 : 0.25, -0.33, 0, 0.32];
  if (name === "ballast") return [0, -0.46, 0, 0.36];
  return [0, 0, 0, 0];
}

let file: Promise<THREE.Group> | undefined;
const read = (base: string) => (file ??= new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(`${base}film/car.glb`).then((g) => g.scene as unknown as THREE.Group));

export class Car extends THREE.Group {
  readonly parts = new Map<string, Part>();
  readonly cut = { value: 9 };

  static async load(base: string, ghost = false): Promise<Car> {
    const scene = await read(base);
    scene.updateMatrixWorld(true);
    const car = new Car();
    scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const name = (o.name || o.parent?.name || "").replace(/_\d+$/, (m: string) => (o.name.startsWith("bearing") ? m : ""));
      const from = o.geometry as THREE.BufferGeometry;
      const to = new THREE.BufferGeometry();
      for (const key of ["position", "normal"]) {
        const a = from.getAttribute(key);
        const v = new Float32Array(a.count * 3);
        for (let i = 0; i < a.count; i++) v.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3);
        to.setAttribute(key, new THREE.BufferAttribute(v, 3));
      }
      to.setIndex(from.getIndex());
      to.applyMatrix4(o.matrixWorld).translate(-MIDDLE, 0, 0);
      to.computeBoundingBox();
      const home = (to.boundingBox as THREE.Box3).getCenter(new THREE.Vector3());
      const body = name === "body";
      // The body keeps its place in its numbers, so that a cutter can run along it.
      if (!body) to.translate(-home.x, -home.y, -home.z);
      else home.set(0, 0, 0);
      const drawn = new Drawn(to, { cut: car.cut, side: body ? 1 : 0, ghost }, 24);
      drawn.name = name;
      drawn.position.copy(home);
      drawn.traverse((m) => (m.userData.part = name));
      const [x, y, z, delay] = leaves(name, home);
      car.parts.set(name, { name, home, away: new THREE.Vector3(x, y, z), delay, drawn });
      car.add(drawn);
    });
    return car;
  }

  /** 0 is a car, 1 are its parts in the air. `rolled`: how far it has driven. */
  arrange(apart: number, rolled = 0): void {
    for (const p of this.parts.values()) {
      const u = 1 - (1 - clamp(apart * 1.4 - p.delay)) ** 3;
      p.drawn.position.copy(p.home).addScaledVector(p.away, u);
      if (p.name.startsWith("wheel")) p.drawn.rotation.z = rolled / WHEEL;
    }
  }
}

/** The solved air around the car: lines, and light that runs along them. */
export async function air(base: string, count: number): Promise<{ object: THREE.LineSegments; clock: { value: number }; show: { value: number } }> {
  const raw = new Int16Array((await fetch(`${base}film/air.bin`).then((r) => r.arrayBuffer())) as ArrayBuffer);
  const N = 64, lines = raw.length / (N * 4);
  const at: number[] = [];
  const along: number[] = [];
  for (let k = 0; k < count; k++) {
    const i = Math.floor(((k * 0.618) % 1) * lines) * N * 4;
    const p = (j: number) => [raw[i + j * 4] / 4096 - MIDDLE, raw[i + j * 4 + 1] / 4096, raw[i + j * 4 + 2] / 4096];
    for (let j = 1; j < N; j++) {
      const a = p(j - 1), b = p(j);
      if (b[0] < a[0] || Math.abs(b[0]) > 1.75) continue; // a line that turns back behind the car is only a tangle
      at.push(...a, ...b);
      along.push(a[0] + k * 1.7, b[0] + k * 1.7);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(at), 3));
  g.setAttribute("along", new THREE.BufferAttribute(new Float32Array(along), 1));
  const clock = { value: 0 }, show = { value: 0 };
  const object = new THREE.LineSegments(g, new THREE.ShaderMaterial({
    uniforms: { clock, show }, transparent: true, depthWrite: false,
    vertexShader: "attribute float along; varying float a; void main() { a = along; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: "varying float a; uniform float clock; uniform float show; void main() { float f = fract(a * 0.55 - clock); float k = 0.10 + 0.9 * pow(f, 5.0); gl_FragColor = vec4(1.0, 0.76, 0.40, k * show); }",
  }));
  return { object, clock, show };
}
