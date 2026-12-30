import * as THREE from "three/webgpu";
import {
  abs, attribute, float, floor, fract, max, mix, mod, positionLocal, positionWorld, smoothstep, step, uniform, uv, vec3,
} from "three/tsl";
import { MIDDLE } from "./car";
import type { Node } from "./looks";

/** Twenty metres, at the car's scale: ten units to the metre. */
export const LENGTH = 200;

/** The world slides past; the car stays under the camera. */
export class Track {
  readonly object = new THREE.Group();
  readonly travelled = uniform(0) as Node;
  readonly speed = uniform(0) as Node;
  readonly show = uniform(0) as Node;
  private gate = new THREE.Group();

  constructor(streaks: number) {
    const lane = new THREE.Mesh(
      new THREE.PlaneGeometry(90, 2.5),
      new THREE.MeshStandardNodeMaterial({ transparent: true, roughness: 0.55 }),
    );
    const n: Node = lane.material;
    const x = positionWorld.x.sub(this.travelled);
    const z = positionWorld.z;
    const edge = smoothstep(0.035, 0.028, abs(abs(z).sub(1.12)));
    const dash = step(0.5, fract(x.mul(0.5))).mul(smoothstep(0.02, 0.014, abs(z)));
    const chevron = smoothstep(0.42, 0.45, abs(fract(x.mul(0.25).add(abs(z).mul(0.35))).sub(0.5)))
      .mul(step(0.5, abs(z))).mul(step(abs(z), 1.0));
    n.colorNode = mix(
      mix(vec3(0.5, 0.04, 0.0005), vec3(0.62, 0.075, 0.003), mix(chevron, float(0.35), smoothstep(0.1, 0.5, this.speed)).mul(0.55)),
      vec3(0.97, 0.96, 0.92),
      max(edge, mix(dash, smoothstep(0.02, 0.014, abs(z)).mul(0.5), smoothstep(0.1, 0.5, this.speed))),
    );
    const far = smoothstep(44, 18, abs(positionWorld.x));
    n.opacityNode = this.show.mul(far);
    lane.rotation.x = -Math.PI / 2;
    lane.position.y = -0.002;
    lane.receiveShadow = true;
    lane.renderOrder = 1;

    // Finish: a chequered gate that arrives with the end of the track.
    const board = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 0.62), new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide }));
    const c = floor(uv().x.mul(16)).add(floor(uv().y.mul(3)));
    (board.material as Node).colorNode = mix(vec3(0.02), vec3(0.95), mod(c, 2));
    board.position.y = 1.62;
    board.rotation.y = Math.PI / 2;
    this.gate.add(board);
    for (const side of [-1, 1]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.07, 1.95, 0.07), new THREE.MeshStandardNodeMaterial({ color: "#101314", roughness: 0.4 }));
      post.position.set(0, 0.97, side * 1.66);
      this.gate.add(post);
    }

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
      const side = u(1) < 0.5 ? -1 : 1;
      from.set([u(2) * 40, 0.1 + 2.6 * u(3) ** 1.4, side * (1.5 + 4 * u(4)), 0.5 + 0.9 * u(5)], i * 4);
      mesh.setMatrixAt(i, new THREE.Matrix4());
    }
    mesh.geometry.setAttribute("origin", new THREE.InstancedBufferAttribute(from, 4));
    const a: Node = attribute("origin", "vec4");
    const x = mod(a.x.add(this.travelled.mul(a.w.mul(0.35).add(0.75))), 40).sub(24);
    const long = this.speed.mul(a.w).mul(2.6).add(0.02);
    (m as Node).positionNode = positionLocal.mul(vec3(long, 0.006, 0.006)).add(vec3(x, a.y, a.z));
    (m as Node).colorNode = mix(vec3(0.03, 0.3, 0.34), vec3(0.95, 0.25, 0.02), step(0.72, fract(a.w.mul(7))));
    (m as Node).opacityNode = this.speed.mul(0.75).mul(smoothstep(float(20), 12, abs(x.add(2))));
    mesh.frustumCulled = false;
    return mesh;
  }

  set(distance: number, speed: number, show: number): void {
    this.object.visible = show > 0.001;
    this.travelled.value = distance;
    this.speed.value = speed;
    this.show.value = show;
    this.gate.position.x = -LENGTH + distance - MIDDLE;
    // Gone once the car is through, so its posts never cross the clock.
    this.gate.visible = this.gate.position.x > -44 && distance < LENGTH - 0.5;
  }
}
