import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import type { Node } from "./looks";

const { attribute, cameraProjectionMatrix, exp, float, Fn, length, mix, modelViewMatrix, mx_noise_float, positionLocal, smoothstep, uniform, uv, vec3, vec4 } =
  TSL as Record<string, Node>;

/** The cartridge opens: cold gas leaves the back of the car. A pure function of time, so it also runs backwards. */
export class Burst {
  readonly object: THREE.InstancedMesh;
  /** Seconds, slowed down, since the cartridge was pierced. */
  readonly age = uniform(0) as Node;

  constructor(count: number) {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
    this.object = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), m, count);
    const seed = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) {
      const u = (k: number) => {
        const s = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453;
        return s - Math.floor(s);
      };
      const turn = u(1) * Math.PI * 2;
      const cone = 0.16 * u(2) ** 0.7;
      seed.set([Math.cos(turn) * cone, Math.sin(turn) * cone, u(3), u(4)], i * 4);
      this.object.setMatrixAt(i, new THREE.Matrix4());
    }
    this.object.geometry.setAttribute("seed", new THREE.InstancedBufferAttribute(seed, 4));
    const s: Node = attribute("seed", "vec4");
    const born = s.z.mul(0.5);
    const old = this.age.sub(born).max(0);
    // Fast out of the nozzle, then the air holds it back.
    const far = float(1).sub(exp(old.mul(-2.6))).mul(s.w.mul(1.5).add(0.9));
    const node: Node = m;
    node.vertexNode = Fn(() => {
      const wander = vec3(0, far.mul(0.1), 0).add(vec3(0, s.y, s.x).mul(far.mul(1.35).add(0.25)));
      const place = vec3(1.02, 0.36, 0).add(vec3(far, 0, 0)).add(wander);
      const view: Node = modelViewMatrix.mul(vec4(place, 1)).toVar();
      const size = mix(float(0.05), float(0.62), far.div(2.4)).mul(s.w.mul(0.6).add(0.7));
      view.xy.addAssign(positionLocal.xy.mul(size));
      return cameraProjectionMatrix.mul(view);
    })();
    const soft = smoothstep(0.5, 0.05, length(uv().sub(0.5)));
    const torn = mx_noise_float(vec3(uv().mul(3.2), s.z.mul(40).add(old))).mul(0.5).add(0.62);
    node.colorNode = mix(vec3(1, 0.97, 0.92), vec3(0.42, 0.37, 0.3), smoothstep(0.2, 1.4, old));
    node.opacityNode = soft.mul(torn).mul(smoothstep(0, 0.03, old)).mul(smoothstep(1.9, 0.5, old)).mul(0.34);
    this.object.frustumCulled = false;
    this.object.renderOrder = 5;
  }

  set(age: number): void {
    this.object.visible = age > 0 && age < 2.4;
    this.age.value = age;
  }
}
