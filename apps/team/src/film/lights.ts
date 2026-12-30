import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { RectAreaLightTexturesLib } from "three/addons/lights/RectAreaLightTexturesLib.js";
import type { Node } from "./looks";

const { attribute, float, mod, positionLocal, smoothstep, uniform, vec3 } = TSL as Record<string, Node>;

/** Between two lamps over the track, in stage units. Ours hang low, as they flicker over a real race car at night. */
export const GAP = 13;
const HIGH = 2.35;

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
    this.object.add(this.bars, ...this.lamps);
  }

  /** One lamp over a car that stands still. x runs along the car, -1 to 1. */
  single(x: number, height: number, power: number): void {
    const [a, b] = this.lamps;
    this.bars.visible = false;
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
    this.bars.visible = show > 0.002;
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
      l.intensity = ((34 * 0.3) / (0.3 + smear) + 1.5) * show;
    });
  }
}
