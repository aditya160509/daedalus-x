import * as THREE from "three/webgpu";
import {
  abs, attribute, cos, float, fract, hash, max, mix, mx_noise_float, normalLocal, positionLocal, positionWorld,
  sin, smoothstep, uv, vec3,
} from "three/tsl";
import { cut, type Node } from "./looks";

const SIZE = { x: 2.24, y: 0.62, z: 0.74 };
const Y = 0.3;

/** Before the car there is a block. A cut runs through it and leaves the car behind. */
export class Block {
  readonly object = new THREE.Group();

  constructor(chips: number) {
    const foam = (): THREE.MeshStandardNodeMaterial => {
      const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.92 });
      const n: Node = m;
      const grain = mx_noise_float(positionWorld.mul(34)).mul(0.5).add(mx_noise_float(positionWorld.mul(120)).mul(0.5));
      n.colorNode = mix(vec3(0.4, 0.39, 0.36), vec3(0.58, 0.57, 0.53), grain.mul(0.5).add(0.5));
      return m;
    };
    const near = smoothstep(0.11, 0, positionWorld.x.sub(cut));
    const heat = vec3(1, 0.24, 0.02);

    const block = new THREE.Mesh(new THREE.BoxGeometry(SIZE.x, SIZE.y, SIZE.z), foam());
    const b: Node = block.material;
    b.maskNode = positionWorld.x.greaterThan(cut);
    b.emissiveNode = heat.mul(near.pow(3)).mul(2.2);
    block.position.y = Y;
    block.castShadow = true;

    // The fresh face where the block is cut open right now.
    const face = new THREE.Mesh(new THREE.PlaneGeometry(SIZE.z, SIZE.y), foam());
    const f: Node = face.material;
    const edge = max(abs(uv().x.sub(0.5)), abs(uv().y.sub(0.5))).mul(2);
    f.emissiveNode = heat.mul(smoothstep(0.9, 1, edge).mul(5).add(0.16));
    face.rotation.y = -Math.PI / 2;
    face.position.y = Y;
    this.face = face;

    // A sheet of light, a little larger than the block.
    const sheet = new THREE.Mesh(
      new THREE.PlaneGeometry(SIZE.z * 1.5, SIZE.y * 1.6),
      new THREE.MeshBasicNodeMaterial({
        transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
      }),
    );
    const s: Node = sheet.material;
    const rim = max(abs(uv().x.sub(0.5)), abs(uv().y.sub(0.5))).mul(2);
    s.colorNode = heat;
    s.opacityNode = smoothstep(0.93, 1, rim).mul(1.6).add(0.05).mul(smoothstep(1, 0.985, rim));
    sheet.rotation.y = -Math.PI / 2;
    sheet.position.y = Y + 0.03;
    this.sheet = sheet;

    this.object.add(block, face, sheet, this.chips(chips));
  }

  private face: THREE.Mesh;
  private sheet: THREE.Mesh;

  /** Chips are a pure function of the cut, so scrolling back puts every one of them back. */
  private chips(count: number): THREE.InstancedMesh {
    const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.9 });
    const mesh = new THREE.InstancedMesh(new THREE.TetrahedronGeometry(1), m, count);
    const from = new Float32Array(count * 4);
    const go = new Float32Array(count * 4);
    const still = new THREE.Matrix4();
    for (let i = 0; i < count; i++) {
      const u = (k: number) => {
        const s = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453;
        return s - Math.floor(s);
      };
      const top = u(1) < 0.6;
      const y = top ? SIZE.y * (0.55 + 0.45 * u(2)) : SIZE.y * u(2);
      const z = (top ? u(3) - 0.5 : (u(3) < 0.5 ? -1 : 1) * (0.34 + 0.16 * u(4))) * SIZE.z;
      from.set([(u(5) - 0.5) * SIZE.x, y, z, 0.004 + 0.016 * u(6) ** 3], i * 4);
      go.set([-0.5 - 1.1 * u(7), 0.5 + 1.5 * u(8), z * 3.2 + (u(9) - 0.5) * 0.9, u(10)], i * 4);
      mesh.setMatrixAt(i, still);
    }
    mesh.geometry.setAttribute("origin", new THREE.InstancedBufferAttribute(from, 4));
    mesh.geometry.setAttribute("throw3", new THREE.InstancedBufferAttribute(go, 4));
    const start: Node = attribute("origin", "vec4");
    const speed: Node = attribute("throw3", "vec4");
    const age: Node = cut.sub(start.x).mul(1.5);
    const alive = smoothstep(0, 0.02, age).mul(smoothstep(1.25, 0.75, age));
    const a = age.mul(speed.w.mul(16).add(5));
    const p = positionLocal;
    const turned = vec3(
      p.x.mul(cos(a)).sub(p.y.mul(sin(a))),
      p.x.mul(sin(a)).add(p.y.mul(cos(a))),
      p.z.mul(cos(a.mul(0.7))).add(p.x.mul(0.3)),
    );
    const fall = vec3(speed.x.mul(age), speed.y.mul(age).sub(age.mul(age).mul(2.3)), speed.z.mul(age));
    const place = start.xyz.add(fall);
    const n: Node = m;
    n.positionNode = turned.mul(start.w).mul(alive).add(vec3(place.x, max(place.y, 0.004), place.z));
    n.normalNode = undefined;
    n.colorNode = mix(vec3(0.6, 0.59, 0.55), vec3(0.44, 0.42, 0.38), fract(hash(speed.w)));
    n.emissiveNode = heatOf(age);
    mesh.frustumCulled = false;
    void normalLocal;
    return mesh;
  }

  set(at: number): void {
    cut.value = at;
    const inside = at > -SIZE.x / 2 && at < SIZE.x / 2;
    this.face.visible = this.sheet.visible = inside;
    this.face.position.x = at - 0.0005;
    this.sheet.position.x = at;
  }
}

const heatOf = (age: Node): Node => vec3(1, 0.3, 0.03).mul(smoothstep(0.16, 0, age)).mul(float(2.4));
