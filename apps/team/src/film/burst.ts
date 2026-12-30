import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import type { Node } from "./looks";

const { cameraPosition, exp, float, Fn, If, Loop, max, min, mix, positionWorld, screenCoordinate, smoothstep, texture3D, uniform, vec3, vec4 } =
  TSL as Record<string, Node>;

const SIZE = 48;
const FROM = new THREE.Vector3(1.0, 0, -1.25);
const TO = new THREE.Vector3(4.6, 1.75, 1.25);
/** The mouth of the cartridge. */
const MOUTH = [1.03, 0.36, 0] as const;

/** Cloud noise that repeats without a seam: four sizes of soft lumps in one small block. */
function noise(): THREE.Data3DTexture {
  const lattice = (n: number, seed: number) => Float32Array.from({ length: n ** 3 }, (_, i) => {
    const s = Math.sin(i * 127.1 + seed * 311.7) * 43758.5453;
    return s - Math.floor(s);
  });
  const layers = [4, 8, 16, 24].map((n, k) => ({ n, v: lattice(n, k + 1), w: 0.5 ** k }));
  const out = new Uint8Array(SIZE ** 3);
  const ease = (t: number) => t * t * (3 - 2 * t);
  const total = layers.reduce((s, l) => s + l.w, 0);
  let i = 0;
  for (let z = 0; z < SIZE; z++)
    for (let y = 0; y < SIZE; y++)
      for (let x = 0; x < SIZE; x++) {
        let sum = 0;
        for (const { n, v, w } of layers) {
          const p = [x, y, z].map((c) => (c / SIZE) * n);
          const a = p.map(Math.floor);
          const f = p.map((c, k) => ease(c - a[k]));
          let s = 0;
          for (let c = 0; c < 8; c++) {
            const o = [c & 1, (c >> 1) & 1, c >> 2];
            const at = o.map((d, k) => (a[k] + d) % n);
            s += v[at[0] + n * (at[1] + n * at[2])] * o.reduce((m, d, k) => m * (d ? f[k] : 1 - f[k]), 1);
          }
          sum += s * w;
        }
        out[i++] = (sum / total) * 255;
      }
  const t = new THREE.Data3DTexture(out, SIZE, SIZE, SIZE);
  t.format = THREE.RedFormat;
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping;
  t.needsUpdate = true;
  return t;
}

/**
 * The cartridge opens: a cloud of cold gas with a real inside. Every pixel walks through it and asks at
 * each step how much gas is there and how much light still reaches it. A pure function of time, so it
 * hangs still when time does and runs backwards when you scroll back.
 */
export class Burst {
  readonly object: THREE.Mesh;
  /** Seconds, slowed down, since the cartridge was pierced. */
  readonly age = uniform(0) as Node;

  constructor(steps: number, shade: number) {
    const cloud = noise();
    const sample = (p: Node): Node => texture3D(cloud, p, 0).r;
    const density = (p: Node): Node => {
      const d = p.x.sub(MOUTH[0]).max(0.0001);
      const front = float(3.3).mul(float(1).sub(exp(this.age.mul(-1.9))));
      // The jet spreads, sinks a little and is thrown about more the further it has come.
      const lump = sample(vec3(p.x.mul(0.42).sub(this.age.mul(0.5)), p.y.mul(0.5), p.z.mul(0.5)));
      const fine = sample(vec3(p.x.mul(1.35).sub(this.age.mul(0.95)), p.y.mul(1.5).add(0.3), p.z.mul(1.5)));
      const wide = d.mul(0.36).add(0.03).mul(lump.mul(1.7).add(0.15));
      const off = p.yz.sub(vec3(MOUTH[1], MOUTH[2], 0).xy.sub(d.mul(d).mul(vec3(0.016, 0, 0).xy))).length();
      const body = smoothstep(wide, wide.mul(0.12), off);
      const ends = smoothstep(front, front.sub(d.mul(0.35).add(0.1)), d);
      const torn = smoothstep(0.47, 0.7, fine.mul(0.66).add(lump.mul(0.34)).add(body.mul(0.11)).add(float(0.2).div(d.mul(6).add(0.6))));
      return body.mul(ends).mul(torn).div(d.mul(1.1).add(0.24)).mul(smoothstep(4.6, 3.2, p.x));
    };
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.BackSide });
    const n: Node = m;
    const gas = Fn(() => {
      const eye = cameraPosition;
      const way = positionWorld.sub(eye).normalize().toVar();
      const a = vec3(...FROM.toArray()).sub(eye).div(way);
      const b = vec3(...TO.toArray()).sub(eye).div(way);
      const lo = min(a, b);
      const hi = max(a, b);
      const start = max(max(lo.x, lo.y), lo.z).max(0);
      const end = min(min(hi.x, hi.y), hi.z);
      const long = end.sub(start).max(0).div(steps);
      const jitter = (TSL.hash as Node)(screenCoordinate.x.add(screenCoordinate.y.mul(1973)));
      const through = float(1).toVar();
      const light = vec3(0).toVar();
      const sun = vec3(-0.25, 0.86, -0.45);
      Loop(steps, ({ i }: { i: Node }) => {
        const p = eye.add(way.mul(start.add(long.mul(float(i).add(jitter))))).toVar();
        const here = density(p).toVar();
        If(here.greaterThan(0.004), () => {
          const above = float(0).toVar();
          for (let k = 1; k <= shade; k++) above.addAssign(density(p.add(sun.mul(0.09 * k * k))).mul(0.09 * (2 * k - 1)));
          const reach = exp(above.mul(-9)).add(exp(above.mul(-1.8)).mul(0.16));
          const glow = vec3(1, 0.95, 0.88).mul(reach.mul(1.05)).add(vec3(0.018, 0.02, 0.025));
          const stop = float(1).sub(exp(here.mul(long).mul(-7.5)));
          light.addAssign(glow.mul(stop).mul(through));
          through.mulAssign(float(1).sub(stop));
        });
      });
      return vec4(light, float(1).sub(through));
    })().toVar();
    n.colorNode = gas.rgb.div(gas.a.max(0.001));
    n.opacityNode = gas.a.mul(smoothstep(0, 0.05, this.age));
    void mix;
    const box = new THREE.BoxGeometry(...TO.clone().sub(FROM).toArray()).translate(...FROM.clone().add(TO).multiplyScalar(0.5).toArray());
    this.object = new THREE.Mesh(box, m);
    this.object.renderOrder = 5;
  }

  set(age: number): void {
    this.object.visible = age > 0;
    this.age.value = age;
  }
}
