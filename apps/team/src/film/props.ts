import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import type { Node } from "./looks";

const { attribute, float, mix, mx_noise_float, normalize, positionLocal, smoothstep, transformNormalToView, uniform, vec3 } = TSL as Record<string, Node>;

/** Where the hand holds the car, on the stage. */
const GRIP = new THREE.Vector3(0.42, 0.33, 0);

/** The one person in the film: a hand in a black glove that puts the car down and lets go. */
export class Hand {
  readonly object = new THREE.Group();
  private open = uniform(0) as Node;

  constructor(file: ArrayBuffer) {
    const [count, corners] = new Uint32Array(file, 0, 2);
    const both = new Int16Array(file, 8, count * 6);
    const index = new Uint16Array(file.slice(8 + count * 12, 8 + count * 12 + corners * 2));
    const shape = (from: number) => {
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(Float32Array.from(both.subarray(from, from + count * 3), (v) => (v / 8192) * 10), 3));
      g.setIndex(new THREE.BufferAttribute(index, 1));
      g.computeVertexNormals();
      return g;
    };
    const hold = shape(0);
    const free = shape(count * 3);
    hold.setAttribute("freeAt", free.getAttribute("position"));
    hold.setAttribute("freeNormal", free.getAttribute("normal"));
    const m = new THREE.MeshPhysicalNodeMaterial({ color: "#0b0b0c", roughness: 0.46, clearcoat: 0.25, clearcoatRoughness: 0.42, side: THREE.DoubleSide });
    const n: Node = m;
    n.positionNode = mix(attribute("position", "vec3"), attribute("freeAt", "vec3"), this.open);
    n.normalNode = transformNormalToView(normalize(mix(attribute("normal", "vec3"), attribute("freeNormal", "vec3"), this.open)));
    n.roughnessNode = float(0.46).add(mx_noise_float(positionLocal.mul(9)).mul(0.1));
    const glove = new THREE.Mesh(hold, m);
    glove.castShadow = true;
    glove.frustumCulled = false;

    // The sleeve of the team, with one thin gold band.
    hold.computeBoundingBox();
    const top = (hold.boundingBox as THREE.Box3).max.y;
    const wrist = new THREE.Vector3();
    const p = hold.getAttribute("position");
    let seen = 0;
    for (let i = 0; i < count; i++) if (p.getY(i) > top - 0.12) (wrist.x += p.getX(i)), (wrist.z += p.getZ(i)), seen++;
    wrist.divideScalar(seen);
    const cloth = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.86 });
    const band = smoothstep(0.03, 0.026, (TSL.abs as Node)(positionLocal.y.sub(0.17)));
    const folds = mx_noise_float(positionLocal.mul(vec3(3, 1.1, 3))).mul(0.045);
    (cloth as Node).colorNode = mix(vec3(0.012), vec3(0.95, 0.56, 0.18), band);
    (cloth as Node).metalnessNode = band;
    (cloth as Node).roughnessNode = mix(float(0.86), float(0.3), band);
    (cloth as Node).positionNode = positionLocal.add(vec3(folds, 0, folds.negate()).mul(smoothstep(0.1, 0.6, positionLocal.y)));
    const sleeve = new THREE.Mesh(
      new THREE.LatheGeometry([[0.33, 0], [0.37, 0.02], [0.385, 0.2], [0.42, 0.6], [0.5, 1.6], [0.58, 4]].map(([r, y]) => new THREE.Vector2(r, y)), 48),
      cloth,
    );
    cloth.side = THREE.DoubleSide;
    sleeve.position.set(wrist.x, top - 0.14, wrist.z);
    sleeve.scale.z = 0.8;
    this.object.add(glove, sleeve);
  }

  /** `raised` is how high the car hangs, `gone` how far the hand has left it. */
  set(raised: number, open: number, gone: number, show: boolean): void {
    this.object.visible = show;
    if (!show) return;
    this.open.value = open;
    this.object.position.copy(GRIP);
    this.object.position.y += raised + gone;
    this.object.position.x += gone * 0.12;
    this.object.rotation.z = -gone * 0.05;
  }
}

/** The gas cartridge in the back of the car, and the steel pin that opens it. */
export class Cartridge {
  readonly object = new THREE.Group();
  private pin = new THREE.Group();
  /** Rides in the car. */
  readonly can: THREE.Mesh;

  constructor() {
    const steel = new THREE.MeshPhysicalNodeMaterial({ color: "#c9ccd2", metalness: 1 });
    // Drawn steel: fine rings around it, so the light breaks into a thin cross.
    (steel as Node).roughnessNode = float(0.24).add(mx_noise_float(vec3(positionLocal.y.mul(160), 0, 0)).mul(0.07));
    const outline = [[0, -0.46], [0.075, -0.45], [0.09, -0.41], [0.09, -0.09], [0.084, -0.05], [0.062, -0.015], [0.042, 0.004], [0.038, 0.05], [0.03, 0.056], [0.0, 0.056]];
    this.can = new THREE.Mesh(new THREE.LatheGeometry(outline.map(([r, y]) => new THREE.Vector2(r, y)), 56), steel);
    this.can.rotation.z = -Math.PI / 2;
    this.can.position.set(0.985, 0.36, 0);
    const needle = new THREE.Mesh(new THREE.ConeGeometry(0.011, 0.34, 20), steel);
    const holder = new THREE.Mesh(new THREE.LatheGeometry([[0.012, 0.14], [0.03, 0.16], [0.03, 0.3], [0.055, 0.32], [0.055, 1.6], [0, 1.6]].map(([r, y]) => new THREE.Vector2(r, y)), 32), steel);
    needle.rotation.z = Math.PI;
    needle.position.y = 0.17;
    this.pin.add(needle, holder);
    this.pin.rotation.z = -Math.PI / 2;
    this.object.add(this.pin);
  }

  /** `near` 0 is far away, 1 has gone through the cap. */
  set(can: boolean, near: number): void {
    this.can.visible = can;
    this.pin.visible = near > 0;
    this.pin.position.set(1.02 + (1 - near) * 0.55, 0.36, 0);
  }
}
