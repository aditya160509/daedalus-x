import * as THREE from "three";
import film from "../../public/film/film.json";
import { air, Car, MIDDLE } from "./car";
import { box, clamp, cog, Drawn, rod, soft } from "./ink";

const STEP = 5.2; // from one station to the next
export const STATIONS = 5;
const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

/** The side view of the car as one line, in the car's own measures. */
function outline(): THREE.Vector3[] {
  const p = [...(film.profile as string).matchAll(/([\d.]+) ([\d.]+)/g)].map((m) => [Number(m[1]), Number(m[2])]);
  const floor = Math.max(...p.map((q) => q[1]));
  return p.map(([x, y]) => V(x / 1000 - MIDDLE, (floor - y) / 1000, 0.345));
}

/**
 * What STEM Racing is, as one machine: a belt with five stations. A plain block rides on it and leaves as our car.
 * `at` runs from 0 to 5 with the scroll. Only the last 1.07 seconds run by themselves: that is how long a race is.
 */
export class Machine {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.OrthographicCamera();
  /** Exactly the first picture of film B: from there the drawing becomes the film. */
  readonly match = new THREE.PerspectiveCamera(24.66, 2.353, 0.05, 60);
  private world = new THREE.Group();
  private product = new THREE.Group();
  private twin!: Car;
  private spin: { o: THREE.Object3D; axis: "x" | "y" | "z"; speed: number; on: number }[] = [];
  private pen = new THREE.Group();
  private line!: THREE.Line;
  private path = outline();
  private cutter = new THREE.Group();
  private chips!: THREE.Points;
  private lamps: Drawn[] = [];
  private pin = new THREE.Group();
  private rack = new THREE.Group();
  private needle = new THREE.Group();
  private wind!: Awaited<ReturnType<typeof air>>;
  private block!: Drawn;
  private frame!: Drawn;
  private focus = 0;
  /** What the visitor has turned it by. */
  yaw = 0;
  pitch = 0;

  static async load(base: string): Promise<Machine> {
    const m = new Machine();
    m.twin = await Car.load(base);
    m.wind = await air(base, 90);
    m.build();
    return m;
  }

  private add(g: THREE.BufferGeometry, to: THREE.Object3D = this.world, hot = 0): Drawn {
    const d = new Drawn(g, { hot });
    to.add(d);
    return d;
  }
  private turning(g: THREE.BufferGeometry, x: number, y: number, z: number, speed: number, on: number, axis: "x" | "y" | "z" = "z", to: THREE.Object3D = this.world): Drawn {
    const d = this.add(g, to);
    d.position.set(x, y, z);
    this.spin.push({ o: d, axis, speed, on });
    return d;
  }

  private build(): void {
    const w = this.world, end = STEP * 4 + 2.2;
    this.scene.add(w);
    // The belt: two rails, rollers, plates, feet.
    for (const z of [-0.62, 0.62]) this.add(box(end + 3, 0.16, 0.1, (end - 3) / 2, -0.12, z));
    for (let x = -2.7; x < end; x += 0.42) this.turning(rod(0.075, 1.12, "z"), x, -0.1, 0, -6, -1);
    this.add(box(end + 2.9, 0.03, 1.02, (end - 3) / 2, -0.015, 0));
    for (let x = -2.3; x < end; x += STEP / 2) {
      for (const z of [-0.6, 0.6]) {
        this.add(box(0.12, 1.02, 0.12, x, -0.7, z));
        this.add(rod(0.13, 0.05, "y", x, -1.23, z));
      }
      this.add(box(0.06, 0.06, 1.1, x, -0.95, 0));
    }
    this.add(box(end + 2.6, 0.05, 0.05, (end - 3) / 2, -0.95, 0));
    for (const x of [-2.1, STEP * 1.5, STEP * 3.5]) {
      this.turning(cog(0.3, 22, 0.07), x, -0.45, 0.78, -1.6, -1);
      this.turning(cog(0.17, 12, 0.07), x + 0.43, -0.45, 0.78, 2.9, -1);
      this.add(box(0.34, 0.34, 0.3, x + 0.43, -0.45, 0.98));
    }
    this.think(0);
    this.test(STEP);
    this.make(STEP * 2);
    this.put(STEP * 3);
    this.race(STEP * 4);
    // What rides on it.
    w.add(this.product);
    const wood = box(2.16, 0.66, 0.68, 0, 0.335, 0);
    this.block = new Drawn(wood, { cut: this.twin.cut, side: -1 });
    this.frame = new Drawn(wood, { ghost: true });
    this.product.add(this.block, this.frame, this.twin, this.wind.object);
    const g = new THREE.BufferGeometry().setFromPoints(this.path);
    this.line = new THREE.Line(g, new THREE.LineBasicMaterial({ color: "#f0c274" }));
    this.product.add(this.line);
    const eye = V((25.9 + 48.2) / 100 - MIDDLE, 0.15, 1.83);
    this.match.position.copy(eye);
    this.match.lookAt(eye.x, 0.144, 0.33);
  }

  private think(x: number): void {
    this.add(box(2.5, 0.12, 0.7, x, -0.02, -1.25));
    this.add(box(0.26, 1.7, 0.26, x - 1.05, 0.8, -1.25));
    this.add(box(0.26, 1.7, 0.26, x + 1.05, 0.8, -1.25));
    for (const y of [1.45, 1.62]) this.add(rod(0.035, 2.3, "x", x, y, -1.25));
    this.turning(cog(0.2, 16, 0.05), x - 1.05, 1.53, -1.05, 1.4, 0);
    this.turning(cog(0.2, 16, 0.05), x + 1.05, 1.53, -1.05, 1.4, 0);
    this.add(rod(0.12, 0.7, "x", x - 0.3, 0.13, -1.12)); // a roll of paper
    this.add(box(0.8, 0.012, 0.4, x + 0.45, 0.05, -1.1));
    const pen = this.pen;
    this.world.add(pen);
    this.add(box(0.3, 0.42, 0.24, 0, 0, 0), pen).name = "sledge";
    this.add(box(0.12, 0.1, 2.05, 0, 0, -0.98), pen).name = "arm";
    this.add(rod(0.03, 1, "y", 0, 0.5, 0), pen).name = "drop";
    this.add(box(0.16, 0.12, 0.16, 0, 0, 0), pen).name = "grip";
    const pencil = new THREE.Group();
    pencil.name = "pencil";
    this.add(rod(0.045, 0.62, "y", 0, 0.45, 0, 0.045, 6), pencil);
    this.add(rod(0.004, 0.13, "y", 0, 0.075, 0, 0.045, 6), pencil, 1);
    this.add(rod(0.065, 0.12, "y", 0, 0.62, 0), pencil);
    pencil.rotation.x = 0.7;
    pen.add(pencil);
  }

  private test(x: number): void {
    const f = -2.0;
    const ring = new THREE.TorusGeometry(0.66, 0.06, 12, 56).rotateY(Math.PI / 2).translate(x + f, 0.7, 0);
    this.add(ring);
    this.add(new THREE.TorusGeometry(0.66, 0.05, 12, 56).rotateY(Math.PI / 2).translate(x + f - 0.34, 0.7, 0));
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      this.add(rod(0.02, 0.34, "x", x + f - 0.17, 0.7 + 0.66 * Math.sin(a), 0.66 * Math.cos(a)));
    }
    const fan = new THREE.Group();
    fan.position.set(x + f - 0.17, 0.7, 0);
    for (let i = 0; i < 7; i++) {
      const blade = new THREE.BoxGeometry(0.02, 0.52, 0.2).rotateY(0.6).translate(0, 0.36, 0).rotateX((i / 7) * Math.PI * 2);
      this.add(blade, fan);
    }
    this.add(rod(0.12, 0.2, "x"), fan);
    this.world.add(fan);
    this.spin.push({ o: fan, axis: "x", speed: 14, on: 1 });
    this.add(rod(0.19, 0.5, "x", x + f - 0.62, 0.7, 0));
    this.add(box(0.3, 0.75, 0.3, x + f - 0.62, -0.02, 0));
    this.add(box(0.6, 0.06, 1.5, x + f - 0.3, -0.42, 0));
    // The scale: what the air holds back.
    this.add(box(0.7, 0.55, 0.12, x + 1.2, 0.32, -1.1));
    this.add(rod(0.2, 0.03, "z", x + 1.2, 0.34, -1.03));
    this.add(box(0.1, 0.5, 0.1, x + 1.2, -0.2, -1.1));
    this.needle.position.set(x + 1.2, 0.27, -1.0);
    this.add(box(0.014, 0.2, 0.01, 0, 0.09, 0), this.needle, 1);
    this.world.add(this.needle);
    for (let i = 0; i < 6; i++) this.add(rod(0.018, 0.06, "z", x + 0.98 + i * 0.09, 0.1, -1.03));
  }

  private make(x: number): void {
    for (const z of [-0.95, 0.95]) {
      this.add(box(2.9, 0.1, 0.2, x, 0.0, z));
      this.add(rod(0.03, 2.8, "x", x, 0.08, z));
    }
    const c = this.cutter;
    for (const z of [-0.95, 0.95]) {
      this.add(box(0.3, 1.35, 0.14, 0, 0.72, z), c);
      this.add(box(0.42, 0.12, 0.26, 0, 0.12, z), c);
    }
    this.add(box(0.26, 0.24, 2.1, 0, 1.42, 0), c);
    this.add(rod(0.03, 1.9, "z", 0.18, 1.42, 0), c);
    const head = new THREE.Group();
    head.name = "head";
    this.add(box(0.3, 0.5, 0.3, 0.2, 1.3, 0), head);
    this.add(rod(0.1, 0.2, "y", 0.2, 0.98, 0, 0.13), head);
    const tool = this.add(rod(0.03, 0.42, "y", 0, 0, 0, 0.03, 5), head, 1);
    tool.position.set(0.2, 0.72, 0);
    this.spin.push({ o: tool, axis: "y", speed: 40, on: 2 });
    this.add(rod(0.09, 0.3, "y", 0.2, 1.68, 0), head);
    c.add(head);
    this.world.add(c);
    this.add(box(0.7, 1.0, 0.5, x + 1.3, 0.1, -1.6)); // its cupboard
    this.add(box(0.4, 0.26, 0.03, x + 1.3, 0.36, -1.33));
    for (let i = 0; i < 4; i++) this.add(rod(0.025, 0.04, "z", x + 1.14 + i * 0.1, 0.12, -1.33));
    const seed = new Float32Array(220);
    for (let i = 0; i < 220; i++) seed[i] = i / 220;
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(660), 3));
    g.setAttribute("seed", new THREE.BufferAttribute(seed, 1));
    this.chips = new THREE.Points(g, new THREE.ShaderMaterial({
      transparent: true, uniforms: { t: { value: 0 }, show: { value: 0 }, big: { value: 3 } },
      vertexShader: /* glsl */ `attribute float seed; uniform float t; uniform float big; varying float k;
        float r(float n) { return fract(sin(n * 91.7) * 4375.5); }
        void main() { float a = fract(t * 1.3 + seed); k = 1.0 - a; float d = r(seed) * 6.283; float s = 0.25 + 0.9 * r(seed + 2.0);
          vec3 p = vec3(cos(d) * s * a, 0.18 + (0.9 + r(seed + 5.0)) * a - 1.9 * a * a, sin(d) * s * a + (r(seed + 9.0) - 0.5) * 0.5);
          p.y = max(p.y, -0.3); gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0); gl_PointSize = big * (0.6 + r(seed + 1.0)); }`,
      fragmentShader: "varying float k; uniform float show; void main() { gl_FragColor = vec4(0.92, 0.78, 0.52, k * show); }",
    }));
    this.chips.frustumCulled = false;
    this.world.add(this.chips);
  }

  private put(x: number): void {
    for (const dx of [-1.35, 1.35]) for (const z of [-0.95, 0.95]) this.add(box(0.1, 2.3, 0.1, x + dx, 0.75, z));
    for (const z of [-0.95, 0.95]) this.add(box(2.8, 0.1, 0.1, x, 1.88, z));
    for (const dx of [-1.35, 1.35]) this.add(box(0.1, 0.1, 1.9, x + dx, 1.88, 0));
    this.rack.position.set(x, 0, 0);
    this.world.add(this.rack);
    this.add(box(0.12, 0.08, 1.9, 0, 1.8, 0), this.rack);
    for (const [dx, z] of [[-0.55, -0.45], [-0.55, 0.45], [0.67, -0.45], [0.67, 0.45], [-0.05, 0], [0.9, 0]]) {
      this.add(rod(0.035, 0.7, "y", dx, 1.5, z), this.rack);
      this.add(rod(0.07, 0.08, "y", dx, 1.13, z), this.rack);
      this.add(box(0.18, 0.12, 0.18, dx, 1.82, z), this.rack);
    }
  }

  private race(x: number): void {
    const g = x - 1.7;
    for (const z of [-0.95, 0.95]) {
      this.add(box(0.12, 2.2, 0.12, g, 0.75, z));
      this.add(box(0.4, 0.06, 0.4, g, -0.35, z));
    }
    this.add(box(0.14, 0.46, 2.1, g, 1.72, 0));
    for (let i = 0; i < 5; i++) {
      const z = (i - 2) * 0.37;
      this.add(rod(0.15, 0.1, "x", g + 0.1, 1.72, z));
      this.lamps.push(this.add(rod(0.115, 0.06, "x", g + 0.16, 1.72, z)));
    }
    this.add(box(0.36, 0.62, 0.62, x + 1.62, 0.3, 0));
    this.add(box(0.7, 0.08, 0.9, x + 1.6, -0.02, 0));
    this.pin.position.set(x + 1.3, 0.31, 0);
    this.add(rod(0.05, 0.3, "x", 0.1, 0, 0), this.pin);
    this.add(rod(0.005, 0.12, "x", -0.1, 0, 0, 0.03), this.pin, 1);
    this.world.add(this.pin);
    for (let i = 0; i < 3; i++) this.add(rod(0.03, 0.05, "z", x + 1.55 + i * 0.09, 0.5, 0.33));
  }

  /** `at` 0 to 5; `gone` seconds since the start of the race, or -1; `now` seconds. */
  pose(at: number, gone: number, now: number, aspect: number, tall: boolean): void {
    const k = Math.min(STATIONS - 1, Math.floor(at)), u = at - k;
    const ride = soft((u - 0.86) / 0.14), work = clamp((u - 0.06) / 0.74); // it works, then rides on
    const x = STEP * (k + (k < STATIONS - 1 ? ride : 0));
    this.product.position.x = x;
    const done = (n: number) => (k > n ? 1 : k === n ? work : 0);
    const [think, test, make, put, race] = [0, 1, 2, 3, 4].map(done);
    for (const s of this.spin) if (s.on < 0 || s.on === k) s.o.rotation[s.axis] = s.speed * (s.on < 0 ? x * 0.9 : now);

    // 1. The pencil runs along the line.
    const n = Math.max(2, Math.ceil(think * this.path.length));
    this.line.geometry.setDrawRange(0, n);
    this.line.visible = make < 0.02;
    const tip = this.path[Math.min(this.path.length - 1, n)];
    const away = k > 0 || u > 0.8 ? soft((k > 0 ? 1 : (u - 0.8) / 0.08)) : 0;
    this.pen.position.set(tip.x, 0, 0);
    for (const c of this.pen.children) {
      if (c.name === "pencil") c.position.set(0, tip.y + away * 0.5, tip.z + 0.005 + away * 0.25);
      if (c.name === "sledge") c.position.set(0, 1.53, -1.25);
      const top = V(0, tip.y + away * 0.5 + 0.47, tip.z + away * 0.25 + 0.42);
      if (c.name === "arm") c.position.set(0, 1.53, top.z + 0.06);
      if (c.name === "grip") c.position.copy(top);
      if (c.name === "drop") { c.position.copy(top); c.scale.y = 1.5 - top.y; }
    }
    // 2. The block becomes glass, and the air runs over the car that is hidden in it.
    const glass = soft(test / 0.18) * (1 - soft((make - 0.0) / 0.05));
    this.block.visible = glass < 0.5 && make < 1;
    this.frame.visible = make < 1;
    this.frame.line.value = 0.25 + 0.75 * (1 - glass);
    this.wind.show.value = glass * (k === 1 ? 1 : 0) * (1 - soft((u - 0.82) / 0.06));
    this.wind.clock.value = now * 0.9;
    this.needle.rotation.z = 0.9 - 1.5 * soft(test * 1.2) + (k === 1 ? 0.05 * Math.sin(now * 17) * test : 0);
    // 3. The cutter goes along, and behind it lies the car.
    const cut = -1.16 + 2.34 * make;
    this.twin.cut.value = make > 0 ? cut : glass > 0.5 ? 9 : -9;
    this.cutter.position.x = STEP * 2 + (make > 0 && make < 1 ? cut : make >= 1 ? 1.55 : -1.55) - 0.2;
    const head = this.cutter.getObjectByName("head");
    if (head) { head.position.z = make > 0 && make < 1 ? 0.27 * Math.sin(now * 5) : 0; head.position.y = -0.12 * soft(make * 12) * (1 - soft((make - 0.95) / 0.05)); }
    this.chips.position.set(this.cutter.position.x + 0.2, 0.45, head?.position.z ?? 0);
    const chips = (this.chips.material as THREE.ShaderMaterial).uniforms;
    chips.t.value = now;
    chips.show.value = make > 0.01 && make < 0.99 && k === 2 ? 1 : 0;
    chips.big.value = Math.min(2, devicePixelRatio) * (tall ? 2 : 3);
    // 4. The parts come down. 5. Five lamps, a pin, gone.
    const open = 1 - soft(put * 1.08);
    const run = gone < 0 ? 0 : THREE.MathUtils.lerp(...this.driven(gone)) * 10;
    this.twin.arrange(0, run);
    for (const p of this.twin.parts.values()) {
      const inside = p.name === "body";
      p.drawn.visible = inside ? glass > 0.5 || make > 0 : put > 0.001 || (glass > 0.5 && k === 1);
      if (!inside && k <= 3 && put < 1) {
        const late = clamp(put * 1.5 - (0.5 - p.delay) * 1.0);
        const h = (1 - (late < 1 ? soft(late) : 1)) * 1;
        if (k === 3) p.drawn.position.copy(p.home).addScaledVector(p.away, h * 0.8).add(V(0, h * 0.95, 0));
      }
      p.drawn.hot.value = k === 3 && !inside && put > 0.001 ? Math.max(0, 1 - Math.abs(put * 1.5 - (0.5 - p.delay) - 0.85) * 3) : 0;
    }
    this.rack.position.y = 0.5 * (1 - open) * (k > 3 ? 1 : soft((put - 0.85) / 0.15));
    this.lamps.forEach((l, i) => (l.hot.value = gone < 0 && race > 0.12 + i * 0.16 ? 1 : 0));
    this.pin.position.x = STEP * 4 + 1.3 - (gone >= 0 ? 0.16 * Math.exp(-gone * 5) : 0);
    this.twin.position.x = -run;

    // The camera goes along. At first it looks straight at the golden edge, then it turns, and one sees how deep it is.
    this.focus += (x - this.focus) * 0.16;
    if (Math.abs(x - this.focus) > STEP * 1.5) this.focus = x;
    const turn = 0.55 * soft(at * 2.4), lift = 0.42 + 0.06 * Math.sin(at);
    const yaw = turn + this.yaw, pitch = clamp(lift + this.pitch, 0.08, 1.2);
    const high = tall ? 6.4 : 4.9;
    const c = this.camera;
    Object.assign(c, { left: (-high * aspect) / 2, right: (high * aspect) / 2, top: high / 2, bottom: -high / 2, near: -30, far: 60 });
    const aim = V(this.focus + (tall ? 0 : -0.1), (tall ? 0.1 : 0.42) - 0.75 * soft(gone / 0.25), 0);
    c.position.copy(aim).add(V(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)).multiplyScalar(12));
    c.lookAt(aim);
    c.updateProjectionMatrix();
  }

  private driven(t: number): [number, number, number] {
    const { t: ts, x: xs } = film.race;
    const i = Math.max(1, ts.findIndex((v: number) => v >= t));
    if (t >= ts[ts.length - 1]) return [xs[xs.length - 1], xs[xs.length - 1] + (t - ts[ts.length - 1]) * 12, 1];
    return [xs[i - 1], xs[i], (t - ts[i - 1]) / (ts[i] - ts[i - 1])];
  }

  /** The car alone, as film B sees it first. */
  still(on: boolean): void {
    this.world.children.forEach((c) => (c.visible = on ? c === this.product : true));
    if (!on) return;
    this.product.position.x = 0;
    this.twin.position.x = 0;
    this.twin.cut.value = 9;
    this.twin.arrange(0, 0);
    this.block.visible = this.frame.visible = this.line.visible = false;
    this.wind.show.value = 0;
    for (const p of this.twin.parts.values()) { p.drawn.visible = true; p.drawn.hot.value = p.name === "body" || p.name === "nose" ? 0.85 : 0; }
  }
}
