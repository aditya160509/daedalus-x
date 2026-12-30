import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { RectAreaLightTexturesLib } from "three/addons/lights/RectAreaLightTexturesLib.js";
import type { Node } from "./looks";

const { attribute, float, mod, positionLocal, smoothstep, uniform, vec3 } = TSL as Record<string, Node>;

/** Between two lamps over the track, in stage units. Ours hang low, as they flicker over a real race car at night. */
export const GAP = 13;
const HIGH = 2.35;
/** The five start lamps: height, the farthest one, and the way from one to the next. */
const ROW = 1.16;
const FAR = 12.6;
const STEP = 2.7;
const WARM = "#fff1dc";
const COLD = "#b9dcff";
/** On the gold itself blue light turns green, so the main light is only just colder than white. */
const COOL = "#f0e9ff";

/** A single light in the dark: where it is, what it looks at, its size and its strength. */
export interface Slit {
  at: [number, number, number];
  to: [number, number, number];
  up: [number, number, number];
  size: [number, number];
  power: number;
  /** How bright the thin edge from behind is. */
  edge: number;
}

/**
 * Two real, long lamps. In the first scene one of them is the only light there is and follows the
 * visitor. On the track they are always the two lamps nearest to the car, so every one that passes
 * slides over the gold.
 */
export class Lights {
  readonly object = new THREE.Group();
  readonly lamps: THREE.RectAreaLight[];
  readonly bars: THREE.InstancedMesh;
  private travelled = uniform(0) as Node;
  private smear = uniform(0) as Node;
  private show = uniform(0) as Node;
  /** The five lamps of the start, and the light that hangs in the air under each. */
  private five: THREE.InstancedMesh;
  private shafts: THREE.InstancedMesh;
  private lit = uniform(0) as Node;

  constructor() {
    THREE.RectAreaLightNode.setLTC(RectAreaLightTexturesLib.init());
    this.lamps = [0, 1].map(() => new THREE.RectAreaLight("#fff1dc", 0, 1, 1));
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const count = 12;
    this.bars = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 0.05, 2.7), m, count);
    const slot = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      slot[i] = i * GAP;
      this.bars.setMatrixAt(i, new THREE.Matrix4());
    }
    this.bars.geometry.setAttribute("slot", new THREE.InstancedBufferAttribute(slot, 1));
    const x = mod((attribute("slot", "float") as Node).add(this.travelled), count * GAP).sub(count * GAP - GAP * 1.5);
    const wide = this.smear.add(0.3);
    const n: Node = m;
    n.positionNode = positionLocal.mul(vec3(wide, 1, 1)).add(vec3(x, HIGH, 0));
    // The same light spread over a longer picture of the lamp.
    n.colorNode = vec3(1, 0.86, 0.66).mul(float(9).mul(0.3).div(wide).add(0.4));
    n.opacityNode = this.show.mul(smoothstep(-(count - 1.5) * GAP, -(count - 5) * GAP, x));
    this.bars.frustumCulled = false;
    const at = new Float32Array(5).map((_, i) => i);
    const order = (g: THREE.BufferGeometry) => g.setAttribute("order", new THREE.InstancedBufferAttribute(at, 1));
    const mine: Node = attribute("order", "float");
    const place = mine.mul(-STEP).add(FAR);
    const on = this.lit.sub(mine).clamp(0, 1);
    const b = new THREE.MeshBasicNodeMaterial();
    (b as Node).positionNode = positionLocal.add(vec3(place, ROW, 0));
    (b as Node).colorNode = vec3(1, 0.87, 0.68).mul(on.mul(7).add(0.004));
    this.five = new THREE.InstancedMesh(new THREE.BoxGeometry(0.16, 0.05, 2.1), b, 5);
    order(this.five.geometry);
    const h = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
    (h as Node).positionNode = positionLocal.add(vec3(place, ROW * 0.5, 0));
    const down = (TSL.uv as Node)();
    const side = smoothstep(0, 0.42, down.x).mul(smoothstep(1, 0.58, down.x));
    (h as Node).colorNode = vec3(1, 0.86, 0.66).mul(on.mul(0.03));
    (h as Node).opacityNode = down.y.pow(2.2).mul(side);
    this.shafts = new THREE.InstancedMesh(new THREE.PlaneGeometry(2.7, ROW).rotateY(Math.PI / 2), h, 5);
    order(this.shafts.geometry);
    for (const m of [this.five, this.shafts]) {
      for (let i = 0; i < 5; i++) m.setMatrixAt(i, new THREE.Matrix4());
      m.frustumCulled = false;
    }
    this.shafts.renderOrder = 6;
    this.object.add(this.bars, this.five, this.shafts, ...this.lamps);
  }

  /** Close by in the dark: one cold light on its way past, and a hair of it from behind. Nothing else. */
  slit(s: Slit): void {
    const [a, b] = this.lamps;
    this.bars.visible = this.five.visible = this.shafts.visible = false;
    a.color.set(COOL);
    b.color.set(COLD);
    [a.width, a.height] = s.size;
    a.up.set(...s.up);
    a.position.set(...s.at);
    a.lookAt(...s.to);
    a.intensity = s.power;
    b.width = 3;
    b.height = 0.05;
    b.up.set(0, 1, 0);
    b.position.set(0.2, 1.15, -1.25);
    b.lookAt(0.1, 0.35, 0);
    b.intensity = s.edge;
  }

  /** `lit` lamps of the five, the farthest first: a shape against the light becomes a car. */
  start(lit: number): void {
    for (const l of this.lamps) l.color.set(WARM);
    this.bars.visible = false;
    this.five.visible = this.shafts.visible = true;
    this.lit.value = lit;
    const glow = (l: THREE.RectAreaLight, i: number, power: number) => {
      l.width = 2.1;
      l.height = 0.2;
      l.up.set(0, 1, 0);
      l.position.set(FAR - STEP * i, ROW, 0);
      l.lookAt(i > 3 ? 0.4 : 0, 0.2, 0);
      l.intensity = power;
    };
    // The farthest ones are helped a little, as any film crew would.
    const now = Math.min(3, Math.max(0, Math.ceil(lit) - 1));
    const last = Math.min(1, Math.max(0, lit - now));
    glow(this.lamps[0], now, [150, 95, 60, 46][now] * (now ? 0.55 + 0.45 * last : last));
    const [, side] = this.lamps;
    if (lit > 4) return glow(side, 4, 36 * (lit - 4));
    // Until the last lamp, a thin light from behind on one side draws the edge of the hand and of the car.
    side.width = 0.3;
    side.height = 2.6;
    side.up.set(0, 1, 0);
    side.position.set(1.9, 1.5, -2.6);
    side.lookAt(0.2, 0.7, 0);
    side.intensity = 16 * Math.min(1, lit);
  }

  /** One lamp over a car that stands still. x runs along the car, -1 to 1. */
  single(x: number, height: number, power: number): void {
    for (const l of this.lamps) l.color.set(WARM);
    const [a, b] = this.lamps;
    this.bars.visible = this.five.visible = this.shafts.visible = false;
    a.width = 0.34;
    a.height = 2.6;
    a.position.set(x * 1.5, 1.35 + height * 0.5, 0.75);
    a.up.set(0.35, 0, 1);
    a.lookAt(x * 1.32, 0.1, 0.05);
    a.intensity = 15 * power;
    // A thin edge from behind, so the far side never melts into the dark.
    b.width = 3.4;
    b.height = 0.12;
    b.up.set(0, 1, 0);
    b.position.set(0.1, 1.15, -1.25);
    b.lookAt(0, 0.35, 0);
    b.intensity = 7 * power;
  }

  /** The lamps over the track. `blur` is how far they travel while the shutter is open. */
  passing(distance: number, blur: number, show: number): void {
    for (const l of this.lamps) l.color.set(WARM);
    this.bars.visible = show > 0.002;
    this.five.visible = this.shafts.visible = false;
    this.travelled.value = distance;
    const smear = Math.min(GAP - 0.3, blur);
    this.smear.value = smear;
    this.show.value = show;
    const first = ((((distance + GAP / 2) % GAP) + GAP) % GAP) - GAP / 2;
    [first, first - (Math.sign(first) || 1) * GAP].forEach((x, i) => {
      const l = this.lamps[i];
      l.width = 0.3 + smear;
      l.height = 2.7;
      l.up.set(0, 0, 1);
      l.position.set(x, HIGH - 0.05, 0);
      l.lookAt(x, 0, 0);
      l.intensity = ((46 * 0.3) / (0.3 + smear) + 1.5) * show;
    });
  }
}
