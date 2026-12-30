import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { RectAreaLightTexturesLib } from "three/addons/lights/RectAreaLightTexturesLib.js";
import type { Node } from "./looks";

const { attribute, float, mix, mx_noise_float, positionLocal, positionWorld, smoothstep, time, uniform, uv, vec3 } = TSL as Record<string, Node>;

/** Half the width of the room, its height, and where its door stands: the car at rest has just come out. */
const WIDE = 2.05;
const TALL = 1.72;
const DOOR = 1.32;
const GATE = 1.32; // half the width of the door
const RISE = 1.5;
const FACE = 6; // the front goes on up past any screen, a tall phone included

/**
 * The box the car comes out of: ribbed steel walls, frames, and a rolling door. From inside, the light
 * is all on the other side of that door, and the car is a black shape in front of it. From outside, the
 * car comes towards us out of the dark.
 */
export class Garage {
  readonly object = new THREE.Group();
  readonly sun: THREE.RectAreaLight;
  private slats: THREE.InstancedMesh;
  private up = uniform(0) as Node;
  private glow = uniform(0) as Node;
  private fog = uniform(0) as Node;

  constructor(layers: number) {
    THREE.RectAreaLightNode.setLTC(RectAreaLightTexturesLib.init());
    const steel = new THREE.MeshStandardNodeMaterial({ metalness: 0.75 });
    const worn = mx_noise_float(positionWorld.mul(vec3(0.7, 2.2, 2.2))).mul(0.5).add(0.5);
    (steel as Node).colorNode = mix(vec3(0.03, 0.03, 0.033), vec3(0.075, 0.073, 0.072), worn);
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
    const cheek = new THREE.InstancedMesh(new THREE.BoxGeometry(0.1, FACE, 6), steel, 2);
    for (const i of [0, 1]) cheek.setMatrixAt(i, m.makeTranslation(DOOR, FACE / 2, (i ? 1 : -1) * (GATE + 3)));
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.14, FACE - RISE, GATE * 2), steel);
    head.position.set(DOOR, (RISE + FACE) / 2, 0);
    this.slats = new THREE.InstancedMesh(new THREE.BoxGeometry(0.05, 0.085, GATE * 2), steel, 16);
    this.slats.frustumCulled = false;

    // Outside: nothing but light.
    const day = new THREE.MeshBasicNodeMaterial();
    const at = uv();
    const soft = smoothstep(0, 0.3, at.x).mul(smoothstep(1, 0.7, at.x)).mul(0.55).add(0.45);
    (day as Node).colorNode = vec3(1, 0.93, 0.82).mul(this.glow).mul(soft).mul(5.5);
    const outside = new THREE.Mesh(new THREE.PlaneGeometry(GATE * 2.4, RISE * 1.1), day);
    outside.rotation.y = Math.PI / 2; // seen from inside only
    outside.position.set(DOOR - 0.7, RISE * 0.55 + 0.01, 0);

    // Mist lies on the floor and stands in the light: thin sheets, one behind the other.
    const mist = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
    const place = attribute("place", "float");
    const drift = vec3(uv().x.mul(3.1).add(place), uv().y.mul(1.7).sub(time.mul(0.05)), place.mul(1.7).add(time.mul(0.07)));
    const curl = mx_noise_float(drift.add(mx_noise_float(drift.mul(2.1)).mul(0.5))).mul(0.5).add(0.5);
    const high = uv().y.mul(1.7);
    const low = smoothstep(0.75, 0, high);
    const beamed = smoothstep(this.up.mul(1.5).add(0.12), this.up.mul(1.5).sub(0.25), high).mul(smoothstep(0.52, 0.12, (TSL.abs as Node)(uv().x.sub(0.5))));
    (mist as Node).positionNode = positionLocal.add(vec3(place, 0.85, 0));
    (mist as Node).colorNode = vec3(1, 0.92, 0.8).mul(this.fog);
    (mist as Node).opacityNode = smoothstep(0.3, 0.85, curl).mul(low.mul(0.14).add(beamed.mul(0.11))).add(beamed.mul(0.022)).mul(smoothstep(0, 0.12, uv().x)).mul(smoothstep(1, 0.88, uv().x));
    const sheets = new THREE.InstancedMesh(new THREE.PlaneGeometry(WIDE * 2, 1.7).rotateY(Math.PI / 2), mist, layers);
    const where = new Float32Array(layers).map((_, i) => -2.6 + (i * 7.1) / Math.max(1, layers - 1));
    sheets.geometry.setAttribute("place", new THREE.InstancedBufferAttribute(where, 1));
    for (let i = 0; i < layers; i++) sheets.setMatrixAt(i, new THREE.Matrix4());
    sheets.frustumCulled = false;
    sheets.renderOrder = 7;

    this.sun = new THREE.RectAreaLight("#fff0d8", 0, GATE * 2, RISE);
    for (const o of [wall, back, post, beam, cheek]) o.frustumCulled = false;
    this.object.add(wall, back, roof, post, beam, cheek, head, this.slats, outside, sheets);
  }

  /** `open` 0 to 1 lifts the door; `light` is how much stands outside; `inside` is where we look from. */
  set(show: boolean, open: number, light: number, inside: boolean): void {
    this.object.visible = show;
    const on = show ? light : 0;
    if (inside) {
      this.sun.height = Math.max(0.02, RISE * open);
      this.sun.width = GATE * 2;
      this.sun.position.set(DOOR - 0.2, (RISE * open) / 2, 0);
      this.sun.lookAt(8, 0.3, 0);
      // The eye gets used to it: the wider the door, the less of the outside burns out.
      this.sun.intensity = 46 * on * (1 - 0.72 * open);
    } else {
      this.sun.height = 1.1;
      this.sun.width = 3.4;
      this.sun.position.set(-4.6, 2.3, 0.9);
      this.sun.lookAt(1.2, 0.25, 0);
      this.sun.intensity = 9 * on;
    }
    if (!show) return;
    this.up.value = inside ? open : 0;
    this.glow.value = on * (1 - 0.62 * open);
    this.fog.value = on * (inside ? 0.5 - 0.3 * open : 0.17);
    const m = new THREE.Matrix4();
    for (let i = 0; i < 16; i++) this.slats.setMatrixAt(i, m.makeTranslation(DOOR, Math.min(RISE + 0.08, 0.05 + i * 0.094 + open * RISE), 0));
    this.slats.instanceMatrix.needsUpdate = true;
  }
}
