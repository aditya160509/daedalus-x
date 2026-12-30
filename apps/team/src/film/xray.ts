import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import type { Node } from "./looks";

const { clamp, float, Fn, length, max, mx_noise_float, screenUV, smoothstep, texture, time, uniform, vec2, vec4 } =
  TSL as Record<string, Node>;

const W = 320;
const H = 180;

/**
 * The liquid window into the car. The pointer paints into a small picture that spreads and fades by
 * itself; where the picture is strong, the inside view shows.
 */
export class Window {
  private front: THREE.RenderTarget;
  private back: THREE.RenderTarget;
  private quad: THREE.QuadMesh;
  private before: Node;
  readonly picture: Node;
  private from = uniform(new THREE.Vector2(-1, -1)) as Node;
  private to = uniform(new THREE.Vector2(-1, -1)) as Node;
  private wide = uniform(1.78) as Node;
  private press = uniform(0) as Node;
  private fade = uniform(0.015) as Node;
  private point = new THREE.Vector2(0.4, 0.5);
  private aim = new THREE.Vector2(0.4, 0.5);
  private still = 0;
  private began = false;
  /** Off for people who asked for less movement. */
  wander = true;

  constructor() {
    const options = { depthBuffer: false, type: THREE.HalfFloatType };
    this.front = new THREE.RenderTarget(W, H, options);
    this.back = new THREE.RenderTarget(W, H, options);
    this.before = texture(this.front.texture);
    this.picture = texture(this.front.texture);
    const paint = Fn(() => {
      const here = screenUV;
      const noise = (seed: number): Node =>
        mx_noise_float(vec2(here.x.mul(this.wide), here.y).mul(7).add(seed).add(time.mul(0.25)));
      const flow = vec2(noise(3), noise(19)).mul(0.0065);
      const step = vec2(2.2 / W, 2.2 / H);
      const read = (offset: Node): Node => this.before.sample(clamp(here.add(offset), 0.002, 0.998)).r;
      const old = max(
        read(flow),
        max(read(flow.add(vec2(step.x, 0))), read(flow.sub(vec2(step.x, 0)))),
        max(read(flow.add(vec2(0, step.y))), read(flow.sub(vec2(0, step.y)))),
      );
      // Distance to the stroke since the last frame, round on any screen shape.
      const scale = vec2(this.wide, 1);
      const a = this.from.mul(scale);
      const line = this.to.mul(scale).sub(a);
      const p = here.mul(scale).sub(a);
      const along = clamp(p.dot(line).div(max(line.dot(line), 1e-6)), 0, 1);
      const d = length(p.sub(line.mul(along)));
      const brush = smoothstep(0.115, 0.02, d.add(noise(41).mul(0.02))).mul(this.press);
      return vec4(max(old.sub(this.fade), brush), 0, 0, 1);
    });
    const m = new THREE.MeshBasicNodeMaterial();
    (m as Node).colorNode = paint();
    m.toneMapped = false;
    this.quad = new THREE.QuadMesh(m);
  }

  /** The window's edge, sharp like the surface of a liquid. */
  get mask(): Node {
    return smoothstep(float(0.3), float(0.335), this.picture.sample(screenUV).r);
  }

  /** x and y from 0 to 1, measured from the top left. */
  move(x: number, y: number): void {
    this.aim.set(x, y);
    this.still = 0;
    if (!this.began) this.point.copy(this.aim);
    this.began = true;
  }

  step(renderer: THREE.WebGPURenderer, dt: number, now: number, aspect: number, active: boolean): void {
    this.still += dt;
    // Nobody is moving the pointer: show the trick anyway, along a slow S over the car.
    if ((this.still > 2 || !this.began) && this.wander) {
      const s = (now % 6.5) / 2.6;
      if (s < 1) this.aim.set(0.24 + 0.52 * s, 0.56 + 0.11 * Math.sin(s * Math.PI * 2));
    }
    this.from.value.copy(this.point);
    this.point.lerp(this.aim, 1 - Math.exp(-dt * 9));
    this.to.value.copy(this.point);
    const speed = this.from.value.distanceTo(this.to.value) / Math.max(dt, 1e-3);
    this.press.value = active ? Math.min(1, speed * 5) : 0;
    this.wide.value = aspect;
    this.fade.value = 0.62 * dt;
    this.before.value = this.front.texture;
    const size = renderer.getRenderTarget();
    renderer.setRenderTarget(this.back);
    this.quad.render(renderer);
    renderer.setRenderTarget(size);
    [this.front, this.back] = [this.back, this.front];
    this.picture.value = this.front.texture;
  }
}
