import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { MIDDLE } from "./car";
import type { Node } from "./looks";

const { abs, attribute, float, floor, fract, max, mix, mod, positionLocal, positionWorld, smoothstep, step, uniform, uv, vec3 } =
  TSL as Record<string, Node>;

/** Twenty metres, at the car's scale: ten units to the metre. */
export const LENGTH = 200;

/** The studio floor becomes the track: white lines slide past, the car stays under the camera. */
export class Track {
  readonly object = new THREE.Group();
  readonly travelled = uniform(0) as Node;
  readonly speed = uniform(0) as Node;
  readonly show = uniform(0) as Node;
  private gate: THREE.Mesh;

  constructor(streaks: number) {
    const lane = new THREE.Mesh(new THREE.PlaneGeometry(90, 2.6), new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false }));
    const n: Node = lane.material;
    const x = positionWorld.x.sub(this.travelled);
    const z = positionWorld.z;
    const edge = smoothstep(0.026, 0.02, abs(abs(z).sub(1.12)));
    // One mark for every metre, melting into a line as the speed rises.
    const near = abs(fract(x.div(10)).sub(0.5)).mul(10);
    const thin = float(1).sub(smoothstep(0.03, 0.4, this.speed)).mul(0.03);
    const mark = smoothstep(thin.add(0.004), thin.sub(0.004), near).mul(step(abs(z), 1.12));
    n.colorNode = vec3(1);
    n.opacityNode = max(edge, mark).mul(0.85).mul(this.show).mul(smoothstep(40, 12, abs(positionWorld.x)));
    lane.rotation.x = -Math.PI / 2;
    lane.position.y = 0.0008;
    lane.renderOrder = 1;

    // The finish is painted on the floor, so nothing ever stands in front of the clock.
    this.gate = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 2.24), new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false }));
    const c = floor(uv().x.mul(3)).add(floor(uv().y.mul(8)));
    (this.gate.material as Node).colorNode = mix(vec3(0.004), vec3(1), mod(c, 2));
    (this.gate.material as Node).opacityNode = this.show;
    this.gate.rotation.x = -Math.PI / 2;
    this.gate.position.y = 0.0009;
    this.gate.renderOrder = 2;
    this.object.add(lane, this.gate, this.streaks(streaks));
  }

  private streaks(count: number): THREE.InstancedMesh {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
    const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), m, count);
    const from = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) {
      const u = (k: number) => {
        const s = Math.sin(i * 45.164 + k * 94.673) * 43758.5453;
        return s - Math.floor(s);
      };
      from.set([u(2) * 40, 0.04 + 0.5 * u(3), -(1.35 + 1.5 * u(4)), 0.5 + 0.9 * u(5)], i * 4);
      mesh.setMatrixAt(i, new THREE.Matrix4());
    }
    mesh.geometry.setAttribute("origin", new THREE.InstancedBufferAttribute(from, 4));
    const a: Node = attribute("origin", "vec4");
    const x = mod(a.x.add(this.travelled.mul(a.w.mul(0.35).add(0.75))), 40).sub(24);
    (m as Node).positionNode = positionLocal.mul(vec3(this.speed.mul(a.w).mul(3.4).add(0.02), 0.0045, 0.0045)).add(vec3(x, a.y, a.z));
    (m as Node).colorNode = mix(vec3(0.9, 0.52, 0.16), vec3(1, 0.86, 0.6), fract(a.w.mul(7)));
    (m as Node).opacityNode = this.speed.mul(0.9).mul(smoothstep(float(20), 12, abs(x.add(2))));
    mesh.frustumCulled = false;
    return mesh;
  }

  set(distance: number, speed: number, show: number): void {
    this.object.visible = show > 0.001;
    this.travelled.value = distance;
    this.speed.value = speed;
    this.show.value = show;
    this.gate.position.x = -LENGTH + distance - MIDDLE;
    this.gate.visible = this.gate.position.x > -44;
  }
}
