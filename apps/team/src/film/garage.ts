import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { RectAreaLightTexturesLib } from "three/addons/lights/RectAreaLightTexturesLib.js";
import type { Node } from "./looks";

const { attribute, float, mix, mx_noise_float, positionLocal, positionWorld, smoothstep, time, uniform, uv, vec3 } = TSL as Record<string, Node>;

/** Half the width of the room, its height, and where its door stands: the car at rest has just come out. */
const WIDE = 1.44;
const TALL = 1.72;
const DOOR = 1.7;
const GATE = 1.24; // half the width of the door
const RISE = 1.5;

/**
 * The box the car comes out of. While its door is shut there is no light in it but two cold lines,
 * where the door does not quite close. Then the door sinks, and the light comes in from the top.
 */
export class Garage {
  readonly object = new THREE.Group();
  readonly sun: THREE.RectAreaLight;
  private slats: THREE.InstancedMesh;
  private leaks: THREE.InstancedMesh;
  private up = uniform(0) as Node;
  private glow = uniform(0) as Node;
  private fog = uniform(0) as Node;
  private beam = uniform(0) as Node;
  private leak = uniform(0) as Node;

  constructor(layers: number) {
    THREE.RectAreaLightNode.setLTC(RectAreaLightTexturesLib.init());
    const steel = new THREE.MeshStandardNodeMaterial({ metalness: 0.75 });
    const worn = mx_noise_float(positionWorld.mul(vec3(0.7, 2.2, 2.2))).mul(0.5).add(0.5);
    (steel as Node).colorNode = mix(vec3(0.012, 0.012, 0.014), vec3(0.034, 0.034, 0.037), worn);
    (steel as Node).roughnessNode = mix(float(0.34), float(0.6), worn);

    // Walls folded like those of a container, one fold every quarter of a unit.
    const folds = 72;
    const wall = new THREE.InstancedMesh(new THREE.BoxGeometry(0.13, TALL, 0.07), steel, folds * 2);
    const m = new THREE.Matrix4();
    for (let i = 0; i < folds * 2; i++) wall.setMatrixAt(i, m.makeTranslation(DOOR + 0.1 + Math.floor(i / 2) * 0.25, TALL / 2, (i % 2 ? 1 : -1) * WIDE));
    const back = new THREE.InstancedMesh(new THREE.BoxGeometry(folds * 0.25, TALL, 0.02), steel, 2);
    for (const i of [0, 1]) back.setMatrixAt(i, m.makeTranslation(DOOR + (folds * 0.25) / 2, TALL / 2, (i ? 1 : -1) * (WIDE + 0.05)));
    const roof = new THREE.Mesh(new THREE.BoxGeometry(folds * 0.25, 0.04, WIDE * 2 + 0.1), steel);
    roof.position.set(DOOR + (folds * 0.25) / 2, TALL + 0.02, 0);

    const end = new THREE.Mesh(new THREE.PlaneGeometry(WIDE * 2.2, TALL * 1.1), new THREE.MeshBasicNodeMaterial({ color: 0x000000, side: THREE.DoubleSide }));
    end.rotation.y = -Math.PI / 2;
    end.position.set(DOOR + folds * 0.25 - 0.2, TALL / 2, 0);

    // A heavy frame at every lamp.
    const frames = 6;
    const bars: [number, number, number, number, number][] = [];
    for (let i = 0; i < frames; i++) {
      const x = DOOR + 0.48 + i * 2.7;
      bars.push([x, TALL / 2, -WIDE + 0.08, 0.16, TALL], [x, TALL / 2, WIDE - 0.08, 0.16, TALL]);
    }
    const post = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 0.16), steel, bars.length);
    bars.forEach(([x, y, z, w, h], i) => post.setMatrixAt(i, m.makeScale(w, h, 1).setPosition(x, y, z)));
    const beam = new THREE.InstancedMesh(new THREE.BoxGeometry(0.16, 0.12, WIDE * 2), steel, frames);
    for (let i = 0; i < frames; i++) beam.setMatrixAt(i, m.makeTranslation(DOOR + 0.48 + i * 2.7, TALL - 0.06, 0));

    // The end wall around the door, and the door of narrow slats that rolls up out of sight.
    const cheek = new THREE.InstancedMesh(new THREE.BoxGeometry(0.16, TALL + 0.05, WIDE - GATE + 0.12), steel, 2);
    for (const i of [0, 1]) cheek.setMatrixAt(i, m.makeTranslation(DOOR, TALL / 2, (i ? 1 : -1) * ((GATE + WIDE + 0.12) / 2)));
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.16, TALL - RISE + 0.05, GATE * 2), steel);
    head.position.set(DOOR, (RISE + TALL + 0.05) / 2, 0);
    this.slats = new THREE.InstancedMesh(new THREE.BoxGeometry(0.05, 0.097, GATE * 2), steel, 16);
    this.slats.frustumCulled = false;

    // Outside: nothing but light.
    const day = new THREE.MeshBasicNodeMaterial();
    const at = uv();
    const soft = smoothstep(0, 0.3, at.x).mul(smoothstep(1, 0.7, at.x)).mul(0.55).add(0.45);
    (day as Node).colorNode = vec3(0.6, 0.84, 1).mul(this.glow).mul(soft).mul(6);
    const outside = new THREE.Mesh(new THREE.PlaneGeometry(WIDE * 2, RISE * 1.1), day);
    outside.rotation.y = Math.PI / 2; // seen from inside only
    outside.position.set(DOOR - 0.7, RISE * 0.55 + 0.01, 0);

    // Mist lies on the floor and stands in the light: thin sheets, one behind the other.
    const mist = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
    const place = attribute("place", "float");
    const drift = vec3(uv().x.mul(3.1).add(place), uv().y.mul(1.7).sub(time.mul(0.05)), place.mul(1.7).add(time.mul(0.07)));
    const curl = mx_noise_float(drift.add(mx_noise_float(drift.mul(2.1)).mul(0.5))).mul(0.5).add(0.5);
    const high = uv().y.mul(1.7);
    const low = smoothstep(0.75, 0, high);
    const sill = this.up.oneMinus().mul(RISE);
    const beamed = smoothstep(sill.sub(0.4), sill.add(0.25), high).mul(smoothstep(0.5, 0.1, (TSL.abs as Node)(uv().x.sub(0.5)))).mul(this.beam);
    (mist as Node).positionNode = positionLocal.add(vec3(place, 0.85, 0));
    (mist as Node).colorNode = vec3(0.62, 0.8, 1).mul(this.fog);
    (mist as Node).opacityNode = smoothstep(0.3, 0.85, curl).mul(low.mul(0.14).add(beamed.mul(0.11))).add(beamed.mul(0.022)).mul(smoothstep(0, 0.12, uv().x)).mul(smoothstep(1, 0.88, uv().x));
    const sheets = new THREE.InstancedMesh(new THREE.PlaneGeometry(WIDE * 2, 1.7).rotateY(Math.PI / 2), mist, layers);
    const where = new Float32Array(layers).map((_, i) => -2.6 + (i * 7.1) / Math.max(1, layers - 1));
    sheets.geometry.setAttribute("place", new THREE.InstancedBufferAttribute(where, 1));
    for (let i = 0; i < layers; i++) sheets.setMatrixAt(i, new THREE.Matrix4());
    sheets.frustumCulled = false;
    sheets.renderOrder = 7;

    // Light finds the two edges of the door. Each line draws itself, from the top down.
    const line = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide });
    const over = (TSL.abs as Node)(uv().x.sub(0.5)).mul(2);
    const drawn = smoothstep(this.leak.oneMinus().sub(0.12), this.leak.oneMinus().add(0.02), uv().y);
    (line as Node).colorNode = vec3(0.52, 0.86, 1).mul(smoothstep(0.1, 0.03, over).mul(9).add(over.oneMinus().max(0).pow(4).mul(0.55))).mul(drawn).mul(this.leak.min(1));
    const leaks = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.34, RISE).rotateY(Math.PI / 2), line, 2);
    for (const i of [0, 1]) leaks.setMatrixAt(i, m.makeTranslation(DOOR + 0.12, RISE / 2, (i ? 1 : -1) * (GATE - 0.02)));
    leaks.renderOrder = 8;
    this.leaks = leaks;

    this.sun = new THREE.RectAreaLight("#bfe0ff", 0, GATE * 2, RISE);
    for (const o of [wall, back, post, beam, cheek, leaks]) o.frustumCulled = false;
    this.object.add(end, wall, back, roof, post, beam, cheek, head, this.slats, outside, sheets, leaks);
  }

  /** `open` 0 to 1 sinks the door; `light` is how much stands outside; `inside` is where we look from; `leak` draws the two lines. */
  set(show: boolean, open: number, light: number, inside: boolean, leak: number): void {
    this.object.visible = show;
    const on = show ? light : 0;
    const gap = RISE * open;
    if (inside) {
      // The light comes in through the gap, over the car, so only its upper edge exists.
      this.sun.height = Math.max(0.02, gap);
      this.sun.width = GATE * 1.5;
      this.sun.position.set(DOOR - 0.15, RISE - gap / 2, 0);
      this.sun.lookAt(7.5, 0.55, 0);
      this.sun.intensity = 42 * on * Math.min(1, open * 6);
    } else {
      // The lamps on the roof of the arena, from the front and a little to one side.
      this.sun.height = 1;
      this.sun.width = 3.2;
      this.sun.position.set(-4.4, 2.5, 1.3);
      this.sun.lookAt(0.8, 0.25, 0);
      this.sun.intensity = 21 * on;
    }
    if (!show) return;
    this.up.value = open;
    this.glow.value = inside ? on * Math.min(1, open * 8) : 0;
    this.fog.value = on * (inside ? 0.5 : 0.13);
    this.beam.value = inside ? Math.min(1, open * 5) : 0;
    this.leak.value = leak;
    this.leaks.visible = leak > 0.001;
    const m = new THREE.Matrix4();
    for (let i = 0; i < 16; i++) {
      const y = 0.05 + i * 0.094 - gap;
      // What has sunk into the floor is gone.
      const left = y < -0.03 ? 0 : 1;
      this.slats.setMatrixAt(i, m.makeScale(left, left, left).setPosition(DOOR, y, 0));
    }
    this.slats.instanceMatrix.needsUpdate = true;
  }
}
