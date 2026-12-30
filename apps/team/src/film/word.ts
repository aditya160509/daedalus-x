import * as THREE from "three/webgpu";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { uniform } from "three/tsl";
import type { Node } from "./looks";

export interface WordData {
  width: number;
  height: number;
  letters: { c: string; x: number; d: string }[];
}

/** GARUDA as flat shapes standing behind the car, one mesh a letter. */
export class Word {
  readonly object = new THREE.Group();
  readonly opacity = uniform(1) as Node;
  readonly color = uniform(new THREE.Color("#f26a12")) as Node;
  private letters: THREE.Mesh[] = [];

  constructor(data: WordData, width: number, tall: number) {
    const k = width / data.width;
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: true });
    (m as Node).colorNode = this.color;
    (m as Node).opacityNode = this.opacity;
    const loader = new SVGLoader();
    for (const letter of data.letters) {
      const { paths } = loader.parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${letter.d}"/></svg>`);
      const g = new THREE.ShapeGeometry(paths.flatMap((p) => p.toShapes()), 10);
      const mesh = new THREE.Mesh(g, m);
      mesh.scale.set(k, k * tall, 1);
      mesh.position.x = (letter.x - data.width / 2) * k;
      this.object.add(mesh);
      this.letters.push(mesh);
    }
  }

  /** 0 below the floor, 1 standing, each letter a moment after the last. */
  rise(amount: number, height: number): void {
    this.letters.forEach((m, i) => {
      const t = THREE.MathUtils.clamp(amount * 1.6 - i * 0.12, 0, 1);
      m.position.y = -height * (1 - t) ** 4;
    });
  }
}
