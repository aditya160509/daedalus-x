import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import type { Node } from "./looks";

const { attribute, float, hash, instanceIndex, mix, smoothstep, time, uniform, uv, vec3 } = TSL as Record<string, Node>;

/** The oval that the first row sits on, in stage units: along the track and across it. */
const LONG = 21;
const WIDE = 8.5;
const LAMPS = 8;

/** A full house at night, out of focus: rows of people, their cameras, and the lamps on the roof. */
export class Arena {
  readonly object = new THREE.Group();
  private show = uniform(0) as Node;
  private alive = uniform(1) as Node;

  constructor(people: number, cameras: number) {
    this.object.add(this.crowd(people), this.flashes(cameras), this.roof(), this.rail());
    for (const o of this.object.children) o.frustumCulled = false;
    this.object.visible = false;
  }

  /** `show` is how much of it the night lets us see; `alive` turns the cameras in the crowd on. */
  set(show: number, alive: boolean): void {
    this.object.visible = show > 0.004;
    this.show.value = show;
    this.alive.value = alive ? 1 : 0;
  }

  /** A seat, `row` 0 to 1 from the rail to the roof, turned towards the track. */
  private seat(angle: number, row: number, size: number): THREE.Matrix4 {
    const out = 1 + row * 0.62;
    const at = new THREE.Vector3(Math.cos(angle) * LONG * out, 0.75 + row * 5.4, Math.sin(angle) * WIDE * (1 + row * 1.1));
    const m = new THREE.Matrix4().lookAt(new THREE.Vector3(0, at.y, 0), at, THREE.Object3D.DEFAULT_UP);
    return m.scale(new THREE.Vector3(-size, size, size)).setPosition(at);
  }

  private crowd(count: number): THREE.InstancedMesh {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const id = float(instanceIndex);
    const lit = hash(id.add(11));
    const cloth = mix(vec3(0.05, 0.075, 0.12), vec3(0.16, 0.115, 0.07), smoothstep(0.86, 0.98, hash(id.add(503))));
    const n: Node = m;
    n.colorNode = cloth.mul(lit.pow(3).mul(1.5).add(0.1));
    n.opacityNode = smoothstep(0.5, 0.3, uv().sub(0.5).length()).mul(this.show);
    const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1.25), m, count);
    const rows = 28;
    for (let i = 0; i < count; i++) {
      const row = (i % rows) / (rows - 1);
      const angle = ((Math.floor(i / rows) + (i % 2) * 0.5 + Math.random() * 0.5) / (count / rows)) * Math.PI * 2;
      mesh.setMatrixAt(i, this.seat(angle, row, 0.15 + Math.random() * 0.06));
    }
    mesh.renderOrder = -3;
    return mesh;
  }

  /** Small, soft and scattered, each a few seconds apart: a sparkle, never a strobe. */
  private flashes(count: number): THREE.InstancedMesh {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
    const id = float(instanceIndex);
    const turn = time.mul(hash(id).mul(0.5).add(0.55)).add(hash(id.add(77)).mul(6.283));
    const pop = (TSL.sin as Node)(turn).max(0).pow(190);
    const d = uv().sub(0.5).length().mul(2);
    const n: Node = m;
    n.colorNode = vec3(0.72, 0.88, 1).mul(16);
    n.opacityNode = smoothstep(1, 0, d).pow(2).mul(pop).mul(this.show).mul(this.alive);
    const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), m, count);
    for (let i = 0; i < count; i++) mesh.setMatrixAt(i, this.seat(Math.random() * Math.PI * 2, Math.random(), 0.3 + Math.random() * 0.35));
    mesh.renderOrder = -2;
    return mesh;
  }

  private roof(): THREE.InstancedMesh {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
    const at = uv().sub(0.5).mul(2);
    const bulbs = smoothstep(0.42, 0.12, (TSL.fract as Node)(uv().mul((TSL.vec2 as Node)(6, 2))).sub(0.5).length());
    const n: Node = m;
    n.colorNode = vec3(0.74, 0.88, 1).mul(bulbs.mul(5).add(0.5));
    n.opacityNode = smoothstep(1, 0.86, (TSL.abs as Node)(at.x)).mul(this.show);
    const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(3.4, 0.75), m, LAMPS);
    for (let i = 0; i < LAMPS; i++) mesh.setMatrixAt(i, this.seat(((i + 0.5) / LAMPS) * Math.PI * 2, 1.12, 1));
    mesh.renderOrder = -2;
    return mesh;
  }

  /** One thin, cold line runs around the whole track. It gives the dark a size. */
  private rail(): THREE.Mesh {
    const g = new THREE.CylinderGeometry(1, 1, 1, 96, 1, true);
    g.scale(LONG * 0.98, 0.5, WIDE * 0.98).translate(0, 0.25, 0);
    g.setAttribute("tall", new THREE.BufferAttribute(new Float32Array(g.getAttribute("position").count).map((_, i) => g.getAttribute("uv").getY(i)), 1));
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const n: Node = m;
    n.colorNode = mix(vec3(0.008, 0.011, 0.016), vec3(0.45, 0.72, 1), smoothstep(0.88, 0.93, attribute("tall", "float")));
    n.opacityNode = this.show;
    const mesh = new THREE.Mesh(g, m);
    mesh.renderOrder = -1;
    return mesh;
  }
}
