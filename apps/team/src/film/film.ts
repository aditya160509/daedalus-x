import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { DecalGeometry } from "three/addons/geometries/DecalGeometry.js";
import { Air } from "./air";
import { Car } from "./car";
import { Burst } from "./burst";
import type { Pose } from "./keys";
import { COLOR, spin, whole, type Node } from "./looks";
import { Track } from "./track";
import { Word, type WordData } from "./word";
import { Window } from "./xray";

const { float, Fn, mix, pass, renderOutput, screenUV, sin, smoothstep, texture, time, uniform, uv, vec2, vec3, vec4 } =
  TSL as Record<string, Node>;

export interface Race {
  time_s: number;
  low_s: number;
  high_s: number;
  peak_m_s: number;
  t: number[];
  x: number[];
  v: number[];
}

/** Everything the page can ask of the picture. */
export interface Shot {
  pose: Pose;
  /** 1 while the X-ray window follows the pointer. */
  window: number;
  /** The inside view over the whole screen: 1 covers it, 2 has drained away. */
  flood: number;
  word: number;
  apart: number;
  laid: number;
  air: number;
  track: number;
  distance: number;
  speed: number;
  charge: number;
  /** Seconds since the cartridge opened, stretched; 0 is before. */
  burst: number;
  /** 0 is air, 1 is the crest's wings. */
  wing: number;
  /** How much the hand in the wind is felt. */
  touch: number;
  lift: number;
  decal: number;
  /** The floor, 1 black and 0 white: its colour, the colour it is wiped to, and how far the wipe has come. */
  floor: number;
  next: number;
  wipe: number;
  leanX: number;
  leanY: number;
}

export type Tier = "high" | "low";
type Rgb = [number, number, number];

export class Film {
  readonly renderer: THREE.WebGPURenderer;
  readonly backend: string;
  readonly window = new Window();
  car!: Car;
  readonly camera = new THREE.PerspectiveCamera(20, 1, 0.05, 160);
  private scene = new THREE.Scene();
  private inside = new THREE.Scene();
  private model = new THREE.Group();
  private air!: Air;
  private track!: Track;
  private burst!: Burst;
  private ray = new THREE.Raycaster();
  private plane = new THREE.Plane(new THREE.Vector3(0, 0, 1), -0.12);
  private point = new THREE.Vector2();
  private word!: Word;
  private ghost!: Word;
  private decal: THREE.Mesh | null = null;
  private plain!: THREE.RenderPipeline;
  private split!: THREE.RenderPipeline;
  private floor = uniform(1) as Node;
  private next = uniform(1) as Node;
  private wipe = uniform(0) as Node;
  private flood = uniform(0) as Node;
  private hole = uniform(1) as Node;
  private under = uniform(1) as Node;
  private lamp = new THREE.SpotLight("#ffffff", 60, 0, 0.34, 1, 1.6);
  private rooms: THREE.Texture[] = [];
  private look = new THREE.Vector3();
  private ratio = 1;
  private width = 1;
  private height = 1;

  private constructor(renderer: THREE.WebGPURenderer, readonly tier: Tier) {
    this.renderer = renderer;
    this.backend = "isWebGPUBackend" in renderer.backend ? "WebGPU" : "WebGL2";
  }

  static async open(canvas: HTMLCanvasElement, base: string, tier: Tier, progress: (part: number) => void): Promise<{ film: Film; race: Race }> {
    // WebGL2 is the path checked in every scene. ?webgpu tries the newer one.
    const force = !new URLSearchParams(location.search).has("webgpu");
    const renderer = new THREE.WebGPURenderer({ canvas, alpha: true, antialias: true, powerPreference: "high-performance", forceWebGL: force });
    await renderer.init();
    // No film curve: the two floor colours must reach the screen exactly as they are written.
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    const film = new Film(renderer, tier);
    const manager = new THREE.LoadingManager();
    manager.onProgress = (_url, done, total) => progress((done / total) * 0.8);
    const [car, air, data, shade] = await Promise.all([
      Car.load(`${base}film/car.glb`, manager),
      fetch(`${base}film/air.bin`).then((r) => r.arrayBuffer()),
      fetch(`${base}film/film.json`).then((r) => r.json() as Promise<{ race: Race; word: WordData }>),
      new THREE.TextureLoader(manager).loadAsync(`${base}film/shadow.webp`),
    ]);
    film.build(car, air, data.word, shade);
    progress(0.9);
    await film.warm();
    progress(1);
    return { film, race: data.race };
  }

  private build(car: Car, air: ArrayBuffer, word: WordData, shade: THREE.Texture): void {
    const { scene, inside } = this;
    this.car = car;
    this.model.add(car.solid);
    scene.add(this.model);
    inside.add(car.ink);

    // Which floor is under this point of the screen: 1 black, 0 white. The wipe is one straight, slanted cut.
    const cut = screenUV.x.add(screenUV.y.sub(0.5).mul(0.16));
    const isDark = mix(this.floor, this.next, smoothstep(0, 0.0012, this.wipe.mul(1.2).sub(0.1).sub(cut)));
    // One lamp over a black floor: the light dies towards the edges. White stays white.
    const away = screenUV.sub(vec2(0.5, 0.62)).mul(vec2(0.8, 1.25)).length();
    const black = mix(vec3(0.0125, 0.0108, 0.0088), vec3(0.0022, 0.0019, 0.0016), smoothstep(0.05, 0.85, away));
    (scene as Node).backgroundNode = mix(vec3(1), black, isDark);
    const shadow = mix(vec3(0.02), vec3(0), isDark);

    this.rooms = [this.studio([0.95, 0.95, 0.95]), this.studio([0.03, 0.025, 0.02])];
    scene.environment = this.rooms[1];
    this.lamp.position.set(-3.1, 7.2, 3.2);
    this.lamp.target.position.set(0, 0, 0);
    this.lamp.castShadow = true;
    this.lamp.shadow.mapSize.setScalar(this.tier === "high" ? 2048 : 1024);
    this.lamp.shadow.camera.near = 3;
    this.lamp.shadow.camera.far = 13;
    this.lamp.shadow.bias = -0.0004;
    this.lamp.shadow.normalBias = 0.01;
    this.lamp.shadow.radius = this.tier === "high" ? 7 : 4;
    scene.add(this.lamp, this.lamp.target);

    // Two shadows, as in a photograph: a tight dark one where the car touches, a wide soft one from the lamp.
    const under = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 1.7), new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false }));
    const u: Node = under.material;
    u.colorNode = shadow;
    const soft = (v: Node): Node => smoothstep(0, 0.16, v).mul(smoothstep(1, 0.84, v));
    u.opacityNode = float(1).sub(texture(shade, uv()).r).pow(0.8).mul(soft(uv().x)).mul(soft(uv().y)).mul(this.under);
    under.rotation.x = -Math.PI / 2;
    under.position.y = 0.001;
    under.renderOrder = 3;
    this.model.add(under);
    const cast = new THREE.Mesh(new THREE.PlaneGeometry(30, 16), new THREE.ShadowNodeMaterial({ transparent: true, depthWrite: false }));
    (cast.material as Node).colorNode = shadow;
    cast.material.opacity = 0.5;
    cast.rotation.x = -Math.PI / 2;
    cast.position.y = 0.0005;
    cast.receiveShadow = true;
    cast.renderOrder = 2;
    scene.add(cast);

    this.word = new Word(word, 4.05, 1.62);
    this.word.color.value.set(COLOR.white);
    this.ghost = new Word(word, 4.05, 1.62);
    this.ghost.color.value.set(COLOR.ink);
    for (const w of [this.word, this.ghost]) {
      w.object.position.set(0.47, 0.003, -1.45);
      w.object.rotation.y = THREE.MathUtils.degToRad(-20);
    }
    scene.add(this.word.object);
    inside.add(this.ghost.object);
    (inside as Node).backgroundNode = vec3(1);

    this.air = new Air(air);
    this.track = new Track(this.tier === "high" ? 200 : 90);
    this.burst = new Burst(this.tier === "high" ? 260 : 120);
    this.model.add(this.air.object);
    scene.add(this.track.object, this.burst.object);

    const options = { samples: 4 };
    const color = pass(scene, this.camera, options).getTextureNode("output");
    const inner = pass(inside, this.camera, options).getTextureNode("output");
    this.plain = new THREE.RenderPipeline(this.renderer);
    this.plain.outputNode = this.finish(color);
    this.split = new THREE.RenderPipeline(this.renderer);
    const wave = sin(screenUV.x.mul(7).add(time.mul(1.4))).mul(0.022).add(sin(screenUV.x.mul(17).sub(time)).mul(0.008));
    const up = screenUV.y.oneMinus().add(wave);
    const line = (f: Node): Node => f.mul(1.12).sub(0.06);
    const full = smoothstep(0, 0.004, line(this.flood.min(1)).sub(up)).mul(smoothstep(0, 0.004, up.sub(line(this.flood.sub(1).max(0)))));
    this.split.outputNode = this.finish(mix(color, inner, this.window.mask.mul(this.hole).max(full)));
    for (const p of [this.plain, this.split]) p.outputColorTransform = false;
  }

  /** One level of noise, only so that the painted floor shows no steps. */
  private finish(color: Node): Node {
    return Fn(() => {
      const shown = renderOutput(color.clamp(0, 1));
      const at = TSL.screenCoordinate.xy.floor() as Node;
      const n = (TSL.hash as Node)(at.x.add(at.y.mul(1973))).sub(0.5);
      return vec4(shown.rgb.add(n.div(255)), 1);
    })();
  }

  /**
   * The room the black paint reflects. Black shows nothing but its lights, so each light is a soft box
   * that is brightest in its middle and fades to its edge; a hard, even rectangle would look like a computer.
   */
  private studio(floor: Rgb): THREE.Texture {
    const room = new THREE.Scene();
    const face = (strip: boolean) => {
      const c = document.createElement("canvas");
      c.width = c.height = 128;
      const g = c.getContext("2d") as CanvasRenderingContext2D;
      const f = strip ? g.createLinearGradient(0, 0, 0, 128) : g.createRadialGradient(64, 64, 2, 64, 64, 88);
      for (const [at, v] of strip ? [[0, 20], [0.3, 255], [0.7, 255], [1, 20]] : [[0, 255], [0.45, 205], [0.8, 90], [1, 24]])
        f.addColorStop(at, `rgb(${v},${v},${v})`);
      g.fillStyle = f;
      g.fillRect(0, 0, 128, 128);
      const t = new THREE.CanvasTexture(c);
      t.colorSpace = THREE.SRGBColorSpace;
      return t;
    };
    const soft = face(false);
    const strip = face(true);
    const box = (w: number, h: number, rgb: Rgb, p: Rgb, map: THREE.Texture | null = soft) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(...rgb), map, side: THREE.DoubleSide }));
      m.position.set(...p);
      m.lookAt(0, 0.3, 0);
      room.add(m);
    };
    const wall = floor.map((v, i) => v * 0.28 + [0.05, 0.042, 0.033][i]) as Rgb;
    room.add(new THREE.Mesh(new THREE.BoxGeometry(26, 14, 26), new THREE.MeshBasicMaterial({ color: new THREE.Color(...wall), side: THREE.BackSide })));
    box(8, 3.4, [11, 10.9, 10.7], [-4.5, 6.6, 4.5]); // the key, upper left, the side the shadows run away from
    box(14, 1.5, [8, 8, 8], [1, 6.8, -3]); // along the top edge
    box(15, 1.3, [2.6, 2.6, 2.6], [1, 3.4, 11]); // a low, wide front light, for the flanks
    box(7, 7, [1.15, 0.98, 0.76], [-9, 2.6, 7]); // two broad, dim fields: without them polished gold goes dark
    box(8, 6, [0.85, 0.72, 0.56], [9, 2.2, 6.5]);
    box(1.3, 9, [8, 8.2, 8.6], [9.5, 2.6, -4.5], strip); // the edge on the far right
    box(1.6, 8, [4, 4, 4.1], [-9.5, 2, -4.5], strip);
    box(22, 22, floor.map((v) => v * 0.55) as Rgb, [0, -6.8, 0], null); // the floor lights the car from below
    const generator = new THREE.PMREMGenerator(this.renderer);
    const { texture: made } = generator.fromScene(room, 0.03);
    generator.dispose();
    return made;
  }

  /** Every shader once, before anyone scrolls, so no scene stutters the first time. */
  private async warm(): Promise<void> {
    this.resize(true);
    this.track.object.visible = this.air.object.visible = this.burst.object.visible = true;
    this.camera.position.set(-2, 1, 6);
    this.camera.lookAt(0, 0.3, 0);
    await this.renderer.compileAsync(this.scene, this.camera);
    await this.renderer.compileAsync(this.inside, this.camera);
    this.plain.render();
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
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2) * this.ratio);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
  }

  /** Trade sharpness for smoothness, one step at a time. */
  ease(by: number): void {
    const next = THREE.MathUtils.clamp(this.ratio * by, 0.5, 1);
    if (next === this.ratio) return;
    this.ratio = next;
    this.resize(true);
  }

  render(s: Shot, dt: number, now: number): void {
    const { pose } = s;
    const { width: w, height: h } = this;
    const aspect = w / h;
    const tall = aspect < 1;
    // On a tall screen stand further back, so the whole car still fits.
    // Laid flat, the parts turn upright with the screen and fill it.
    const lying = tall ? s.laid : 0;
    const back = THREE.MathUtils.lerp(tall ? 1 + (1 - aspect) * 3.1 : Math.max(1, 1.62 / aspect), 1.74, lying);
    this.look.set(...pose.t);
    this.camera.position.set(...pose.p).sub(this.look).multiplyScalar(back).add(this.look);
    const quiet = 1 - s.laid;
    this.camera.position.x += s.leanX * 0.2 * quiet;
    this.camera.position.y += s.leanY * 0.1 * quiet;
    this.camera.fov = pose.fov;
    this.camera.lookAt(this.look);
    if (lying) this.camera.rotateZ((lying * Math.PI) / 2);
    this.camera.setViewOffset(w, h, tall ? 0 : -pose.shift * w, (tall && pose.shift ? -0.14 : -0.028 * lying) * h, w, h);
    this.camera.updateMatrixWorld();

    this.floor.value = s.floor;
    this.next.value = s.next;
    this.wipe.value = s.wipe;
    this.scene.environment = this.rooms[(s.wipe > 0.5 ? s.next : s.floor) > 0.5 ? 1 : 0];
    this.scene.environmentIntensity = pose.studio;
    this.scene.environmentRotation.y = s.leanX * 0.1;
    this.lamp.intensity = 30 * pose.lamp;

    whole.value = 1 - s.apart;
    spin.value = THREE.MathUtils.smoothstep(s.speed, 0.12, 0.5);
    this.car.arrange(s.apart, s.laid, s.apart * 0.42, s.distance);
    const { solid, ink } = this.car;
    for (const g of [solid, ink]) {
      g.position.set(s.charge ? Math.sin(now * 80) * 0.003 * s.charge : -s.lift * 1.2, s.lift, 0);
      g.rotation.z = s.lift ? -Math.min(0.32, s.lift * 0.2) : 0;
    }
    this.under.value = 0.92 * (1 - Math.min(1, (s.apart + s.lift) * 3.2));

    this.air.object.visible = s.air > 0.002;
    this.air.show.value = s.air;
    this.air.wing.value = s.wing;
    this.air.dark.value = (s.wipe > 0.5 ? s.next : s.floor) > 0.5 ? 1 : 0;
    if (s.touch > 0) {
      this.ray.setFromCamera(this.point, this.camera);
      if (!this.ray.ray.intersectPlane(this.plane, this.air.hand.value)) this.air.hand.value.set(0, -9, 0);
    } else this.air.hand.value.set(0, -9, 0);
    this.air.clock.value = now * 0.5;
    this.air.pixel.value = (2 * Math.tan((pose.fov * Math.PI) / 360)) / (h * this.renderer.getPixelRatio());
    this.track.set(s.distance, s.speed, s.track);
    this.burst.set(s.burst);

    const words = s.word > 0.002;
    this.word.object.visible = this.ghost.object.visible = words;
    if (words)
      for (const word of [this.word, this.ghost]) {
        word.object.scale.set(tall ? 0.66 : 1, tall ? 0.9 : 1, 1);
        word.rise(s.word, 0.95);
      }
    if (this.decal) this.decal.visible = s.decal > 0.01;
    this.flood.value = s.flood;
    this.hole.value = s.window;

    const both = s.window > 0 || (s.flood > 0 && s.flood < 2);
    if (both) this.window.step(this.renderer, dt, now, aspect, s.window > 0);
    (both ? this.split : this.plain).render();
  }

  /** The pointer, 0 to 1 from the top left. */
  aim(x: number, y: number): void {
    this.point.set(x * 2 - 1, 1 - y * 2);
    this.window.move(x, y);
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
    const m = new THREE.MeshBasicNodeMaterial({ map, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -6 });
    this.decal = new THREE.Mesh(g, m);
    this.decal.renderOrder = 4;
    this.car.solid.add(this.decal);
  }

  /** Where a part is on the screen, in CSS pixels. */
  screen(part: string): { x: number; y: number } {
    const p = this.car.at(part, this.look).project(this.camera);
    return { x: ((p.x + 1) / 2) * this.width, y: ((1 - p.y) / 2) * this.height };
  }
}
