import * as THREE from "three/webgpu";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import * as TSL from "three/tsl";
import type { Node } from "./looks";

const { positionWorld, uniform, vec3 } = TSL as Record<string, Node>;

export interface WordData {
  width: number;
  height: number;
  letters: { c: string; x: number; d: string }[];
}

/** GARUDA as flat shapes standing behind the car, one mesh a letter. */
export class Word {
  readonly object = new THREE.Group();
  private lamp = uniform(0) as Node;
  private power = uniform(0) as Node;

  constructor(data: WordData, width: number, tall: number) {
    const k = width / data.width;
    const m = new THREE.MeshBasicNodeMaterial();
    // Lit like a wall: bright under the lamp, fading along it, never quite gone.
    const far = positionWorld.x.sub(this.lamp.mul(1.35)).div(1.25);
    (m as Node).colorNode = vec3(1, 0.94, 0.86).mul(far.mul(far).negate().exp().mul(1.05).add(0.085)).mul(this.power);
    const loader = new SVGLoader();
    for (const letter of data.letters) {
      const { paths } = loader.parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${letter.d}"/></svg>`);
      const g = new THREE.ShapeGeometry(paths.flatMap((p) => p.toShapes()), 10);
      const mesh = new THREE.Mesh(g, m);
      mesh.scale.set(k, k * tall, 1);
      mesh.position.x = (letter.x - data.width / 2) * k;
      this.object.add(mesh);
    }
  }

  /** Where the lamp hangs, and how bright it burns. */
  light(x: number, power: number): void {
    this.lamp.value = x;
    this.power.value = power;
  }
}
