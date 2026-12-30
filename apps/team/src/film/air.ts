import * as THREE from "three/webgpu";
import {
  abs, attribute, cameraProjectionMatrix, cross, float, Fn, fract, max, mix, modelViewMatrix, normalize,
  smoothstep, uniform, varyingProperty, vec3, vec4,
} from "three/tsl";
import { MIDDLE } from "./car";
import type { Node } from "./looks";

const POINTS = 56;

/** The solved air around our own car, as thin ribbons that light runs along. */
export class Air {
  readonly object: THREE.Mesh;
  readonly show = uniform(0) as Node;
  readonly clock = uniform(0) as Node;
  /** Size of one screen pixel at distance 1, so a line never gets too thin to draw. */
  readonly pixel = uniform(0.001) as Node;
  readonly stretch = uniform(0) as Node;

  constructor(file: ArrayBuffer) {
    const raw = new Int16Array(file);
    const lines = raw.length / (POINTS * 4);
    const n = lines * POINTS * 2;
    const position = new Float32Array(n * 3);
    const tangent = new Float32Array(n * 3);
    const info = new Float32Array(n * 4); // side, time from the start, speed, offset
    const index: number[] = [];
    const at = (l: number, i: number, c: number) =>
      raw[(l * POINTS + Math.min(POINTS - 1, Math.max(0, i))) * 4 + c] / 4096;
    for (let l = 0; l < lines; l++) {
      let clock = 0;
      const offset = (l * 0.618) % 1;
      for (let i = 0; i < POINTS; i++) {
        const d = [0, 1, 2].map((c) => at(l, i + 1, c) - at(l, i - 1, c));
        clock += Math.hypot(...d) / 2 / Math.max(0.2, at(l, i, 3));
        for (const side of [0, 1]) {
          const k = (l * POINTS + i) * 2 + side;
          position.set([at(l, i, 0) - MIDDLE, at(l, i, 1), at(l, i, 2)], k * 3);
          tangent.set(d, k * 3);
          info.set([side * 2 - 1, clock, at(l, i, 3), offset], k * 4);
        }
        if (i < POINTS - 1) {
          const k = (l * POINTS + i) * 2;
          index.push(k, k + 1, k + 2, k + 1, k + 3, k + 2);
        }
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(position, 3));
    g.setAttribute("tangent3", new THREE.BufferAttribute(tangent, 3));
    g.setAttribute("info", new THREE.BufferAttribute(info, 4));
    g.setIndex(index);
    const m = new THREE.MeshBasicNodeMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    });
    const node: Node = m;
    const data: Node = attribute("info", "vec4");
    const thin: Node = varyingProperty("float", "thin");
    node.vertexNode = Fn(() => {
      const view: Node = modelViewMatrix.mul(vec4(attribute("position", "vec3") as Node, 1)).toVar();
      const along = modelViewMatrix.mul(vec4(attribute("tangent3", "vec3") as Node, 0)).xyz;
      const across = normalize(cross(along, view.xyz));
      const wide = max(0.0036, view.z.negate().mul(this.pixel).mul(1.05));
      thin.assign(float(0.0036).div(wide));
      view.xyz.addAssign(across.mul(data.x).mul(wide));
      return cameraProjectionMatrix.mul(view);
    })();
    const pulse = fract(data.y.mul(0.42).sub(this.clock).add(data.w));
    const head = smoothstep(float(0.45).sub(this.stretch.mul(0.4)), 1, pulse);
    const speed = data.z;
    const color = mix(
      mix(vec3(0.02, 0.34, 0.42), vec3(0.45, 0.93, 0.94), smoothstep(0.35, 1, speed)),
      vec3(1, 0.42, 0.08),
      smoothstep(1.02, 1.14, speed),
    );
    node.colorNode = color.mul(head.mul(1.3).add(0.35));
    const ends = smoothstep(0, 0.12, data.y).mul(smoothstep(5.2, 4, data.y));
    node.opacityNode = smoothstep(1, 0.15, abs(data.x)).mul(head.mul(0.7).add(0.09).mul(thin)).mul(ends).mul(this.show);
    m.toneMapped = false;
    this.object = new THREE.Mesh(g, m);
    this.object.frustumCulled = false;
    this.object.renderOrder = 4;
  }
}
