import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { DecalGeometry } from "three/addons/geometries/DecalGeometry.js";
import type { Node } from "./looks";

const { abs, float, smoothstep, texture, uniform, uv, vec3 } = TSL as Record<string, Node>;

/** Where the crest sits on the bodywork, and how wide it is. */
export const BADGE = new THREE.Vector3(0.3, 0.235, 0.26);
const SIZE = 0.3;

/** The team's crest on the flank. It is almost not there, until the light reaches it. */
export class Flare {
  readonly star: THREE.Mesh;
  private sweep = uniform(-1) as Node;
  private power = uniform(0) as Node;
  private crest: THREE.Mesh | null = null;

  constructor() {
    const p = uv().sub(0.5).mul(2);
    const ray = (x: Node, y: Node, thin: number, long: number): Node => float(thin).div(abs(y).add(thin)).pow(2).mul(smoothstep(long, 0, abs(x)).pow(2));
    const a = p.x.mul(0.866).add(p.y.mul(0.5));
    const b = p.y.mul(0.866).sub(p.x.mul(0.5));
    const c = p.x.mul(0.5).add(p.y.mul(0.866));
    const d = p.y.mul(0.5).sub(p.x.mul(0.866));
    const core = smoothstep(0.34, 0, p.length()).pow(5);
    // One long level streak, as from the lens of a film camera, and two short ones across it.
    const shape = ray(p.x, p.y, 0.006, 1).add(ray(a, b, 0.005, 0.42).mul(0.45)).add(ray(c, d, 0.005, 0.42).mul(0.45)).add(core.mul(0.8));
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending });
    (m as Node).colorNode = vec3(0.62, 0.84, 1).mul(shape).mul(this.power).mul(7);
    this.star = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.5), m);
    this.star.renderOrder = 9;
    this.star.visible = false;
  }

  /** Lays the drawing on the real bodywork. */
  async badge(svg: string, body: THREE.Mesh, home: THREE.Vector3): Promise<void> {
    const box = /viewBox="([^"]+)"/.exec(svg)?.[1].split(/\s+/).map(Number) ?? [0, 0, 1, 1];
    const image = new Image();
    const sized = svg.replaceAll("currentColor", "#fff").replace("<svg", `<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="${Math.round((1024 * box[3]) / box[2])}"`);
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(sized)}`;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    canvas.getContext("2d")?.drawImage(image, 0, 0);
    const map = new THREE.CanvasTexture(canvas);
    map.anisotropy = 8;
    const old = body.matrixWorld.clone();
    body.matrixWorld.makeTranslation(home);
    const g = new DecalGeometry(body, BADGE, new THREE.Euler(), new THREE.Vector3(SIZE, (SIZE * canvas.height) / canvas.width, 0.34));
    body.matrixWorld.copy(old);
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -8 });
    const near = smoothstep(0.42, 0, abs(uv().x.sub(this.sweep)));
    (m as Node).colorNode = vec3(0.06, 0.035, 0.012).add(vec3(0.66, 0.86, 1).mul(near.pow(2).mul(5).add(this.power.mul(3.5))));
    (m as Node).opacityNode = texture(map, uv()).a;
    this.crest = new THREE.Mesh(g, m);
    this.crest.renderOrder = 5;
  }

  get mesh(): THREE.Mesh | null {
    return this.crest;
  }

  /** `sweep` is where the light is on the crest, 0 to 1; `power` is the flash itself. */
  set(show: boolean, sweep: number, power: number, camera: THREE.Camera): void {
    if (this.crest) this.crest.visible = show;
    this.star.visible = show && power > 0.002;
    this.sweep.value = sweep;
    this.power.value = power;
    this.star.position.set(BADGE.x + 0.002, BADGE.y + 0.004, 0.17);
    this.star.quaternion.copy(camera.quaternion);
    this.star.scale.setScalar(0.55 + 0.45 * power);
  }
}
