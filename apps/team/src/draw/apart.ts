import * as THREE from "three";
import { air, Car } from "./car";
import { clamp } from "./ink";

/** Our car as a drawing one can turn, pull apart and touch. */
export class Apart {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.OrthographicCamera();
  yaw = 0.62;
  pitch = 0.42;
  open = 0;
  goal = 0;
  chosen = "";
  windy = false;
  private car!: Car;
  private wind!: Awaited<ReturnType<typeof air>>;
  private ray = new THREE.Raycaster();

  static async load(base: string): Promise<Apart> {
    const a = new Apart();
    a.car = await Car.load(base);
    a.wind = await air(base, 150);
    a.scene.add(a.car, a.wind.object);
    return a;
  }

  pose(now: number, dt: number, aspect: number, tall: boolean): void {
    this.open += (this.goal - this.open) * (1 - Math.exp(-dt * 6));
    this.car.arrange(this.open);
    const kind = (n: string) => n.replace(/_.*/, "");
    for (const p of this.car.parts.values()) {
      const on = this.chosen !== "" && kind(p.name) === this.chosen;
      p.drawn.hot.value += ((on ? 1 : 0) - p.drawn.hot.value) * (1 - Math.exp(-dt * 10));
      p.drawn.pale.value += ((this.chosen && !on ? 1 : 0) - p.drawn.pale.value) * (1 - Math.exp(-dt * 10));
    }
    this.wind.show.value += ((this.windy ? 1 : 0) - this.wind.show.value) * (1 - Math.exp(-dt * 5));
    this.wind.clock.value = now * 0.8;
    const c = this.camera, wide = tall ? 3.5 + 1.1 * this.open : 4.4 + 1.6 * this.open, high = wide / aspect;
    Object.assign(c, { left: -wide / 2, right: wide / 2, top: high / 2, bottom: -high / 2, near: -30, far: 60 });
    const aim = new THREE.Vector3(0, 0.28 + 0.05 * this.open, 0);
    const p = clamp(this.pitch, -0.2, 1.45);
    c.position.copy(aim).add(new THREE.Vector3(Math.sin(this.yaw) * Math.cos(p), Math.sin(p), Math.cos(this.yaw) * Math.cos(p)).multiplyScalar(12));
    c.lookAt(aim);
    c.updateProjectionMatrix();
  }

  /** Which kind of part lies under a place on the screen (-1 to 1). */
  touch(x: number, y: number): string {
    this.ray.setFromCamera(new THREE.Vector2(x, y), this.camera);
    const faces = [...this.car.parts.values()].map((p) => p.drawn.face);
    const hit = this.ray.intersectObjects(faces, false)[0];
    return hit ? String(hit.object.userData.part).replace(/_.*/, "") : "";
  }
}
