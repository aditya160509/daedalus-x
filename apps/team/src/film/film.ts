import * as THREE from "three/webgpu";
import { DecalGeometry } from "three/addons/geometries/DecalGeometry.js";
import { bloom } from "three/addons/tsl/display/BloomNode.js";
import { hashBlur } from "three/addons/tsl/display/hashBlur.js";
import { dof } from "three/addons/tsl/display/DepthOfFieldNode.js";
import * as TSL from "three/tsl";
import { Air } from "./air";
import { Car, MIDDLE } from "./car";
import { Block } from "./carve";
import { Desk } from "./desk";
import type { Pose } from "./keys";
import { cut, PAINT, spin, whole, type Node } from "./looks";
import { LENGTH, Track } from "./track";
import { Word, type WordData } from "./word";
import { Window } from "./xray";

const { float, Fn, renderOutput, vec4, fract, hash, max, mix, mx_noise_float, positionWorld, screenCoordinate, pass, screenUV, sin, smoothstep, texture, time, uniform, uv, vec2, vec3, reflector } = TSL as Record<string, Node>;

export interface Race {
  time_s: number;
  peak_m_s: number;
  t: number[];
  x: number[];
  v: number[];
}

/** Everything the page can ask of the picture. */
export interface Shot {
  pose: Pose;
  /** The X-ray scene: 1 while the window follows the pointer. */
  window: number;
  /** The inside view covering the whole screen, 0 to 1. */
  flood: number;
  word: number;
  /** Position of the cut, 0 before the nose and 1 past the tail; null when there is no block. */
  carve: number | null;
  /** Focus blur, 0 to 1, and the part that stays sharp. */
  blur: number;
  focus: string;
  apart: number;
  air: number;
  yaw: number;
  track: number;
  distance: number;
  speed: number;
  charge: number;
  desk: number;
  shake: number;
  flash: number;
  lift: number;
  decal: number;
  leanX: number;
  leanY: number;
}

export type Tier = "high" | "low";

export class Film {
  readonly renderer: THREE.WebGPURenderer;
  readonly backend: string;
  readonly window = new Window();
  car!: Car;
  readonly camera = new THREE.PerspectiveCamera(21, 1, 0.05, 160);
  private scene = new THREE.Scene();
  private inside = new THREE.Scene();
  private model = new THREE.Group();
  private twin = new THREE.Group();
  private block!: Block;
  private air!: Air;
  private track!: Track;
  private desk!: Desk;
  private word!: Word;
  private ghost!: Word;
  private decal: THREE.Mesh | null = null;
  private plain!: THREE.RenderPipeline;
  private split!: THREE.RenderPipeline;
  private sky = uniform(new THREE.Color("#fff")) as Node;
  private floor = uniform(new THREE.Color("#fff")) as Node;
  private horizon = uniform(0.6) as Node;
  private glowTint = uniform(new THREE.Color("#fff")) as Node;
  private glowAt = uniform(new THREE.Vector2(0.5, 0.45)) as Node;
  private beam = uniform(0) as Node;
  private gloss = uniform(0.1) as Node;
  private focal = uniform(5) as Node;
  private blur = uniform(0) as Node;
  private deep: THREE.RenderPipeline | null = null;
  private mirror: THREE.Mesh | null = null;
  private flood = uniform(0) as Node;
  private hole = uniform(1) as Node;
  private glow = uniform(0) as Node;
  private flash = uniform(0) as Node;
  private under = uniform(0.8) as Node;
  private shape = uniform(1.78) as Node;
  private lamp = new THREE.SpotLight("#fff6ea", 60, 0, 0.42, 0.9, 1.6);
  private rim = new THREE.DirectionalLight("#dff6ff", 1.4);
  private look = new THREE.Vector3();
  private ratio = 1;
  private width = 1;
  private height = 1;

  private constructor(renderer: THREE.WebGPURenderer, readonly tier: Tier) {
    this.renderer = renderer;
    this.backend = "isWebGPUBackend" in renderer.backend ? "WebGPU" : "WebGL2";
  }

  static async open(canvas: HTMLCanvasElement, base: string, tier: Tier, progress: (part: number) => void): Promise<{ film: Film; race: Race; profile: string }> {
    // WebGL2 is the path checked in every scene. ?webgpu tries the newer one.
    const force = !new URLSearchParams(location.search).has("webgpu");
    const renderer = new THREE.WebGPURenderer({ canvas, antialias: true, powerPreference: "high-performance", forceWebGL: force });
    await renderer.init();
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.toneMappingExposure = 1.06;
    renderer.shadowMap.enabled = tier === "high";
    renderer.shadowMap.type = THREE.PCFShadowMap;
    const film = new Film(renderer, tier);
    const manager = new THREE.LoadingManager();
    manager.onProgress = (_url, done, total) => progress((done / total) * 0.8);
    const [car, air, data, shade] = await Promise.all([
      Car.load(`${base}film/car.glb`, manager),
      fetch(`${base}film/air.bin`).then((r) => r.arrayBuffer()),
      fetch(`${base}film/film.json`).then((r) => r.json() as Promise<{ race: Race; word: WordData; profile: string }>),
      new THREE.TextureLoader(manager).loadAsync(`${base}film/shadow.webp`),
    ]);
    film.build(car, air, data.word, shade);
    progress(0.9);
    await film.warm();
    progress(1);
    return { film, race: data.race, profile: data.profile };
  }

  private build(car: Car, air: ArrayBuffer, word: WordData, shade: THREE.Texture): void {
    const { scene, inside } = this;
    this.car = car;
    this.model.add(car.solid);
    this.twin.add(car.ink);
    scene.add(this.model);
    inside.add(this.twin);

    const back = this.backdrop();
    (scene as Node).backgroundNode = back;

    scene.environment = this.studio();
    this.lamp.position.set(-1.6, 5.2, 3.4);
    this.lamp.target.position.set(0, 0.2, 0);
    this.lamp.castShadow = this.tier === "high";
    this.lamp.shadow.mapSize.set(2048, 2048);
    this.lamp.shadow.camera.near = 2;
    this.lamp.shadow.camera.far = 11;
    this.lamp.shadow.bias = -0.0006;
    this.lamp.shadow.normalBias = 0.012;
    this.lamp.shadow.radius = 5;
    this.rim.position.set(3, 2.4, -4);
    scene.add(this.lamp, this.lamp.target, this.rim);

    const under = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 1.7), new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false }));
    const u: Node = under.material;
    u.colorNode = vec3(0.004, 0.02, 0.024);
    const fade = smoothstep(0, 0.16, uv().x).mul(smoothstep(1, 0.84, uv().x)).mul(smoothstep(0, 0.16, uv().y)).mul(smoothstep(1, 0.84, uv().y));
    u.opacityNode = float(1).sub(texture(shade, uv()).r).pow(0.85).mul(fade).mul(this.under);
    under.rotation.x = -Math.PI / 2;
    under.position.y = 0.001;
    under.renderOrder = 2;
    this.model.add(under);

    if (this.tier === "high") {
      // A polished floor: a soft copy of the car, fading with distance from it.
      const copy: Node = reflector({ resolutionScale: 0.5, bounces: false });
      copy.target.rotateX(-Math.PI / 2);
      copy.target.position.y = -0.002;
      scene.add(copy.target);
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(9, 5), new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false }));
      const f: Node = floor.material;
      f.colorNode = (hashBlur(copy, float(0.012), { repeats: float(14) } as never) as Node).rgb;
      const reach = positionWorld.xz.mul(vec2(0.42, 0.62)).length();
      f.opacityNode = smoothstep(1, 0.25, reach).mul(this.gloss);
      floor.rotation.x = -Math.PI / 2;
      floor.position.y = -0.002;
      floor.renderOrder = 0;
      this.mirror = floor;
      scene.add(floor);
    }

    const cast = new THREE.Mesh(new THREE.PlaneGeometry(30, 16), new THREE.ShadowNodeMaterial({ opacity: 0.32, transparent: true, depthWrite: false }));
    cast.rotation.x = -Math.PI / 2;
    cast.position.y = 0.0005;
    cast.receiveShadow = true;
    scene.add(cast);

    this.word = new Word(word, 3.95, 2.0);
    this.ghost = new Word(word, 3.95, 2.0);
    this.ghost.color.value.set("#b94300");
    for (const w of [this.word, this.ghost]) {
      w.object.position.set(0.47, 0.005, -1.45);
      w.object.rotation.y = THREE.MathUtils.degToRad(-20);
    }
    scene.add(this.word.object);
    inside.add(this.ghost.object);
    (inside as Node).backgroundNode = vec3(...new THREE.Color(PAINT.orange).toArray());

    this.block = new Block(this.tier === "high" ? 2200 : 700);
    this.air = new Air(air);
    this.track = new Track(this.tier === "high" ? 260 : 110);
    this.desk = new Desk();
    this.model.add(this.air.object);
    scene.add(this.block.object, this.track.object, this.desk.object);

    const options = { samples: this.tier === "high" ? 4 : 2 };
    const outer = pass(scene, this.camera, options);
    const color = outer.getTextureNode("output");
    const inner = pass(inside, this.camera, options).getTextureNode("output");
    const lit: Node = this.tier === "high" ? color.add((bloom(color, 0.42, 0.62, 0.98) as Node).mul(vec3(1, 0.7, 0.5)).mul(this.glow)) : color;
    this.plain = new THREE.RenderPipeline(this.renderer);
    this.plain.outputNode = this.finish(mix(lit, vec3(1), this.flash));
    if (this.tier === "high") {
      this.deep = new THREE.RenderPipeline(this.renderer);
      this.deep.outputNode = this.finish(dof(color, outer.getViewZNode(), this.focal, float(1.5), this.blur.mul(2.6)) as Node);
    }
    this.split = new THREE.RenderPipeline(this.renderer);
    // The full wipe rises from the floor, 0 to 1, and leaves through the top, 1 to 2.
    const wave = sin(screenUV.x.mul(7).add(time.mul(1.4))).mul(0.022).add(sin(screenUV.x.mul(17).sub(time)).mul(0.008));
    const up = screenUV.y.oneMinus().add(wave);
    const line = (f: Node): Node => f.mul(1.12).sub(0.06);
    const wipe = smoothstep(0, 0.004, line(this.flood.min(1)).sub(up)).mul(smoothstep(0, 0.004, up.sub(line(this.flood.sub(1).max(0)))));
    const seen = this.window.mask.mul(this.hole).max(wipe);
    this.split.outputNode = this.finish(mix(color, inner, seen));
    for (const p of [this.plain, this.split, this.deep]) if (p) p.outputColorTransform = false;
  }

  /**
   * The finish of a film print, in the numbers the screen shows: a soft curve, warm light, cool shade,
   * colours that get denser instead of brighter, and fine grain that also hides steps in dark gradients.
   */
  private finish(color: Node): Node {
    const shown = renderOutput(color);
    return Fn(() => {
      let c: Node = shown.rgb.clamp(0, 1);
      const weigh = vec3(0.2126, 0.7152, 0.0722);
      const most = c.r.max(c.g).max(c.b);
      const chroma = most.sub(c.r.min(c.g).min(c.b));
      c = c.mul(float(1).sub(smoothstep(0.15, 0.85, chroma).mul(0.07)));
      const steep = c.mul(c).mul(float(3).sub(c.mul(2)));
      c = mix(c, steep, 0.24);
      const y = c.dot(weigh);
      const high = smoothstep(0.42, 0.82, y).mul(float(1).sub(smoothstep(0.88, 1, y).mul(0.7)));
      const shade = smoothstep(0.42, 0.08, y).mul(smoothstep(0, 0.05, y));
      c = c.add(vec3(0.016, 0.002, -0.018).mul(high)).add(vec3(-0.012, 0.002, 0.014).mul(shade));
      const y2 = c.dot(weigh);
      c = mix(vec3(y2), c, float(1.07));
      const at = screenCoordinate.xy.floor();
      const n = hash(at.x.add(at.y.mul(1973)).add(fract(time).mul(60).floor().mul(7919))).sub(0.5);
      return vec4(c.add(n.mul(y2.mul(float(1).sub(y2)).mul(0.05).add(0.012))), 1);
    })();
  }

  /**
   * The studio behind the car. Four things are mixed: a wall that falls to the floor, a coloured
   * lamp glowing on the wall, slow drifts in that light, and beams from the top left.
   */
  private backdrop(): Node {
    return Fn(() => {
      const at = screenUV;
      const wide = vec2(at.x.mul(this.shape), at.y);
      const slow = time.mul(0.035);
      const bend = vec2(mx_noise_float(wide.mul(1.1).add(slow)), mx_noise_float(wide.mul(1.1).add(7.3).sub(slow)));
      const p = at.add(bend.mul(0.09));
      const wall = mix(this.sky, this.floor, smoothstep(this.horizon.sub(0.3), this.horizon.add(0.26), p.y));
      const lamp = p.sub(this.glowAt).mul(vec2(this.shape.mul(0.62), 1)).length();
      const halo = smoothstep(0.78, 0, lamp).pow(1.7);
      let color: Node = mix(wall, this.glowTint, halo.mul(0.85));
      const ray = wide.sub(vec2(-0.15, -0.35));
      const angle = ray.y.div(max(ray.x, 0.01));
      const shaft = mx_noise_float(vec2(angle.mul(5.5), slow.mul(3))).mul(0.5).add(0.5).pow(2.2);
      color = color.add(this.glowTint.mul(shaft).mul(smoothstep(1.7, 0.15, ray.length())).mul(this.beam));
      const corner = at.sub(vec2(0.5, 0.5)).mul(vec2(1, 1.1)).length();
      return color.mul(float(1).sub(smoothstep(0.38, 0.86, corner).mul(0.34)));
    })();
  }

  /** What the paint reflects: a long softbox, two strips behind, and dark cards to shape the sides. */
  private studio(): THREE.Texture {
    const room = new THREE.Scene();
    room.background = new THREE.Color(0.075, 0.085, 0.09);
    const card = (p: [number, number, number], s: [number, number], light: number, tint = "#ffffff") => {
      const m = new THREE.Mesh(
        new THREE.PlaneGeometry(...s),
        new THREE.MeshBasicMaterial({ color: new THREE.Color(tint).multiplyScalar(light), side: THREE.DoubleSide }),
      );
      m.position.set(...p);
      m.lookAt(0, 0, 0);
      room.add(m);
    };
    // Each light is built from strips that fade out, so an edge on the paint is soft on one side.
    const fade = (p: [number, number, number], s: [number, number], light: number, step: [number, number, number], tint?: string) => {
      for (let i = 0; i < 5; i++)
        card([p[0] + step[0] * i, p[1] + step[1] * i, p[2] + step[2] * i], s, light * 0.46 ** i, tint);
    };
    fade([0, 4.2, 0.4], [10, 0.62], 17, [0, -0.12, 0.6]);
    card([0, 4, -1.6], [10, 0.22], 9, "#dff5ff");
    fade([-6, 1.4, -1.8], [0.5, 4.4], 12, [0.05, 0, 0.5], "#d9f7ff");
    fade([5.4, 1.5, -2.8], [0.5, 4.4], 13, [0.1, 0, 0.5], "#ffe3c8");
    card([0.4, 0.1, 7], [8, 0.9], 0.75);
    card([0, 1.5, 6.4], [9, 0.7], 0.015);
    card([-3.4, 0.4, 5], [1.5, 3], 0.01);
    card([4.2, 0.4, 5], [1.5, 3], 0.01);
    card([0, -4, 0], [16, 16], 0.12, "#8fd4d8");
    const generator = new THREE.PMREMGenerator(this.renderer);
    const { texture: made } = generator.fromScene(room, 0.018);
    generator.dispose();
    return made;
  }

  /** Every shader once, before anyone scrolls, so no scene stutters the first time. */
  private async warm(): Promise<void> {
    this.resize(true);
    this.block.object.visible = this.track.object.visible = this.air.object.visible = this.desk.object.visible = true;
    this.desk.set(1);
    this.camera.position.set(-2, 1, 6);
    this.camera.lookAt(0, 0.3, 0);
    await this.renderer.compileAsync(this.scene, this.camera);
    await this.renderer.compileAsync(this.inside, this.camera);
    this.plain.render();
    this.deep?.render();
    this.window.step(this.renderer, 0.016, 0, 1.7, false);
    this.split.render();
  }

  resize(force = false): void {
    const w = window.innerWidth;
    const h = window.innerHeight;
    // A phone's address bar changes the height all the time; ignore that.
    if (!force && w === this.width && Math.abs(h - this.height) < 120) return;
    this.width = w;
    this.height = h;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, this.tier === "high" ? 1.75 : 1.35) * this.ratio);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
  }

  /** Trade sharpness for smoothness, one step at a time. */
  ease(by: number): void {
    const next = THREE.MathUtils.clamp(this.ratio * by, 0.55, 1);
    if (next === this.ratio) return;
    this.ratio = next;
    this.resize(true);
  }

  get aspect(): number {
    return this.camera.aspect;
  }

  render(s: Shot, dt: number, now: number): void {
    const { pose } = s;
    const tall = this.camera.aspect < 1;
    // On a tall screen stand further back, so the whole car still fits. Close-ups stay close.
    const near = s.decal ? 0 : Math.min(1, Math.abs(pose.shift) / 0.2);
    const back = tall ? 1 + (1 - this.camera.aspect) * (3.1 - 2.1 * near) : Math.max(1, 1.5 / this.camera.aspect);
    this.look.set(...pose.t);
    this.camera.position.set(...pose.p).sub(this.look).multiplyScalar(back).add(this.look);
    this.camera.position.x += s.leanX * 0.22;
    this.camera.position.y += s.leanY * 0.12;
    if (s.shake) {
      this.camera.position.x += Math.sin(now * 71) * 0.03 * s.shake;
      this.camera.position.y += Math.sin(now * 93 + 1) * 0.03 * s.shake;
    }
    this.camera.fov = pose.fov;
    this.camera.lookAt(this.look);
    const { width: w, height: h } = this;
    this.camera.setViewOffset(w, h, tall ? 0 : -pose.shift * w, tall ? (s.decal && pose.shift ? -0.13 : -0.07 * near) * h : 0, w, h);
    this.camera.updateMatrixWorld();

    this.sky.value.set(pose.sky);
    this.floor.value.set(pose.floor);
    this.glowTint.value.set(pose.glow);
    this.glowAt.value.set(pose.lampX + s.leanX * -0.04, pose.lampY);
    this.beam.value = pose.beam;
    this.gloss.value = pose.gloss;
    this.shape.value = this.camera.aspect;
    if (this.mirror) this.mirror.visible = this.ratio > 0.7 && s.flood === 0 && s.track < 0.01;
    whole.value = 1 - s.apart;
    spin.value = THREE.MathUtils.smoothstep(s.speed, 0.12, 0.5);
    const level = this.look.set(this.camera.position.x * -1.5, 0, this.camera.position.z * -1.5).project(this.camera).y;
    this.horizon.value = THREE.MathUtils.clamp(0.5 - level / 2, 0.3, 0.85);
    this.scene.environmentIntensity = pose.studio;
    this.scene.environmentRotation.y = s.leanX * 0.12;
    this.lamp.intensity = 17 * pose.lamp;
    this.rim.intensity = 0.9 * pose.lamp;

    const raise = s.apart * 0.35 + s.lift;
    this.car.explode(s.apart);
    this.car.roll(s.distance);
    for (const g of [this.model, this.twin]) g.rotation.y = s.yaw;
    this.car.solid.position.y = this.car.ink.position.y = raise;
    this.car.solid.rotation.z = this.car.ink.rotation.z = s.lift ? -Math.min(0.32, s.lift * 0.2) : 0;
    this.car.solid.position.x = this.car.ink.position.x = s.charge ? Math.sin(now * 80) * 0.004 * s.charge : -s.lift * 1.2;
    this.under.value = pose.shadow * (1 - Math.min(1, raise * 3.2));

    this.block.object.visible = s.carve !== null;
    if (s.carve === null) cut.value = 99;
    else this.block.set(-1.18 + s.carve * 2.5);
    this.glow.value = s.carve !== null && s.carve > 0 && s.carve < 1 ? 1 : 0.3;

    this.air.object.visible = s.air > 0.002;
    this.air.show.value = s.air;
    this.air.pixel.value = (2 * Math.tan((this.camera.fov * Math.PI) / 360)) / (this.height * this.renderer.getPixelRatio());
    this.air.clock.value = now * (0.5 + s.air * 0.1);
    this.track.set(s.distance, s.speed, s.track);
    this.desk.set(s.desk);

    const words = s.word > 0.002;
    this.word.object.visible = this.ghost.object.visible = words;
    if (words) {
      for (const w of [this.word, this.ghost]) w.object.scale.set(tall ? 0.66 : 1, tall ? 1.05 : 1, 1);
      this.word.rise(s.word, 0.95);
      this.ghost.rise(s.word, 0.95);
    }
    this.word.opacity.value = 1;
    this.ghost.opacity.value = THREE.MathUtils.clamp(1 - s.flood, 0.001, 1);
    if (this.decal) this.decal.visible = s.decal > 0.01;
    this.flash.value = s.flash;
    this.flood.value = s.flood;
    this.hole.value = s.window;

    const both = s.window > 0 || (s.flood > 0 && s.flood < 2);
    if (both) this.window.step(this.renderer, dt, now, this.camera.aspect, s.window > 0);
    const deep = this.deep && s.blur > 0.02 && this.ratio > 0.7 ? this.deep : null;
    if (deep) {
      this.blur.value = s.blur;
      this.focal.value = this.car.at(s.focus, this.look).distanceTo(this.camera.position);
    }
    (both ? this.split : (deep ?? this.plain)).render();
  }

  /** Puts a picture on the side of the real bodywork. */
  sponsor(picture: HTMLCanvasElement | null): void {
    if (this.decal) {
      this.decal.removeFromParent();
      this.decal.geometry.dispose();
      this.decal = null;
    }
    const body = this.car.solid.getObjectByName("body");
    if (!picture || !(body instanceof THREE.Mesh)) return;
    const old = body.matrixWorld.clone();
    const home = this.car.parts.get("body")?.home ?? new THREE.Vector3();
    body.matrixWorld.makeTranslation(home);
    const wide = 0.42;
    const g = new DecalGeometry(body, new THREE.Vector3(0.27, 0.235, 0.26), new THREE.Euler(0, 0, 0), new THREE.Vector3(wide, (wide * picture.height) / picture.width, 0.34));
    body.matrixWorld.copy(old);
    const map = new THREE.CanvasTexture(picture);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 8;
    const m = new THREE.MeshPhysicalNodeMaterial({ map, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -6, roughness: 0.35, clearcoat: 1, clearcoatRoughness: 0.05 });
    this.decal = new THREE.Mesh(g, m);
    this.decal.renderOrder = 3;
    this.car.solid.add(this.decal);
  }

  /** The part under a point of the screen, and where parts are on screen. */
  pick(x: number, y: number): string | null {
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2((x / this.width) * 2 - 1, 1 - (y / this.height) * 2), this.camera);
    return ray.intersectObject(this.car.solid, true).find((h) => h.object.name)?.object.name ?? null;
  }

  screen(part: string): { x: number; y: number } {
    const p = this.car.at(part, this.look).project(this.camera);
    return { x: ((p.x + 1) / 2) * this.width, y: ((1 - p.y) / 2) * this.height };
  }
}

export { LENGTH, MIDDLE };
