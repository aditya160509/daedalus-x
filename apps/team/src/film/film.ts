import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { bloom } from "three/addons/tsl/display/BloomNode.js";
import { dof } from "three/addons/tsl/display/DepthOfFieldNode.js";
import { DecalGeometry } from "three/addons/geometries/DecalGeometry.js";
import { Air } from "./air";
import { Car } from "./car";
import { Burst } from "./burst";
import type { Pose } from "./keys";
import { Garage } from "./garage";
import { Lights, type Slit } from "./lights";
import { Arena } from "./arena";
import { Flare } from "./flare";
import { CREST } from "../mark";
import { night, setPressure, spin, touch, whole, type Node } from "./looks";
import { Track } from "./track";
import { Cartridge, Hand } from "./props";

const { abs, float, Fn, luminance, max, mix, mx_noise_float, normalize, normalWorld, pass, positionWorld, positionViewDirection, reflector, renderOutput, screenUV, smoothstep, step, texture, uniform, uv, vec2, vec3, vec4 } =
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
  /** The first lamp: where it hangs along the car and how high, -1 to 1, and how bright it burns. */
  lampX: number;
  lampY: number;
  power: number;
  /** 1 while that lamp is the only light. */
  alone: number;
  /** The sheet of light that shows the inside: where it is on the screen, 0 to 1, or outside of that. */
  scan: number;
  /** How many of the five start lamps burn, or -1 when they are not there. */
  start: number;
  /** The garage around the car: whether it is there, how far its door is up, how much light is behind it. */
  garage: boolean;
  door: number;
  sun: number;
  /** Whether we look from inside the garage. */
  inside: boolean;
  /** How far back the car still is as it rolls out. */
  roll: number;
  /** The one light of a detail in the dark, or null. */
  slit: Slit | null;
  /** The two lines of light along the shut door, 0 to 1. */
  leak: number;
  /** The crest on the flank: where the light is on it, 0 to 1, or null when it is not there; and the flash. */
  sweep: number | null;
  flash: number;
  /** How much of the arena can be seen. */
  crowd: number;
  /** The hand: how high it holds the car, how open it is, how far it has gone. */
  held: number;
  open: number;
  gone: number;
  /** The pin at the cartridge: 0 is away, 1 is through. */
  pin: number;
  /** The picture itself fades to black. */
  black: number;
  /** How much the camera is shaken by the car. */
  shake: number;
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
  /** One beat of the wings: 0 is at rest, 1 is all the way down. */
  beat: number;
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
  private hand!: Hand;
  private garage!: Garage;
  private arena!: Arena;
  private flare = new Flare();
  private cartridge!: Cartridge;
  private black = uniform(0) as Node;
  private lights!: Lights;
  private isDark!: Node;
  private scan = uniform(-1) as Node;
  private focus = uniform(6) as Node;
  private range = uniform(1.6) as Node;
  private bokeh = uniform(0) as Node;
  private gloss = uniform(1) as Node;
  private rush = uniform(0) as Node;
  private went = 0;
  /** Set for people who asked for less movement. */
  calm = false;
  private decal: THREE.Mesh | null = null;
  private plain!: THREE.RenderPipeline;
  private split!: THREE.RenderPipeline;
  private floor = uniform(1) as Node;
  private next = uniform(1) as Node;
  private wipe = uniform(0) as Node;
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
    // The film curve is in finish(): only the dark scenes have one, so that the white floor stays exactly white.
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    const film = new Film(renderer, tier);
    const manager = new THREE.LoadingManager();
    manager.onProgress = (_url, done, total) => progress((done / total) * 0.8);
    setPressure(await fetch(`${base}film/pressure.bin`).then((r) => r.arrayBuffer()));
    const [car, air, data, shade, hand] = await Promise.all([
      Car.load(`${base}film/car.glb`, manager),
      fetch(`${base}film/air.bin`).then((r) => r.arrayBuffer()),
      fetch(`${base}film/film.json`).then((r) => r.json() as Promise<{ race: Race }>),
      new THREE.TextureLoader(manager).loadAsync(`${base}film/shadow.webp`),
      fetch(`${base}film/hand.bin`).then((r) => r.arrayBuffer()),
    ]);
    film.build(car, air, hand, shade);
    const body = car.solid.getObjectByName("body");
    if (body instanceof THREE.Mesh) await film.flare.badge(CREST, body, car.parts.get("body")?.home ?? new THREE.Vector3()).catch(() => undefined);
    if (film.flare.mesh) car.solid.add(film.flare.mesh);
    progress(0.9);
    await film.warm();
    progress(1);
    return { film, race: data.race };
  }

  private build(car: Car, air: ArrayBuffer, hand: ArrayBuffer, shade: THREE.Texture): void {
    const { scene, inside } = this;
    this.car = car;
    this.model.add(car.solid);
    scene.add(this.model);
    inside.add(car.ink);

    // Which floor is under this point of the screen: 1 black, 0 white. The wipe is one straight, slanted cut.
    const cut = screenUV.x.add(screenUV.y.sub(0.5).mul(0.16));
    const isDark = mix(this.floor, this.next, smoothstep(0, 0.0012, this.wipe.mul(1.2).sub(0.1).sub(cut)));
    this.isDark = isDark;
    // One lamp over a black floor: the light dies towards the edges. White stays white.
    const away = screenUV.sub(vec2(0.5, 0.62)).mul(vec2(0.8, 1.25)).length();
    const black = mix(vec3(0.0052, 0.0046, 0.0039), vec3(0.0016, 0.0014, 0.0012), smoothstep(0.05, 0.85, away));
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

    this.hand = new Hand(hand);
    this.cartridge = new Cartridge();
    scene.add(this.hand.object);
    this.model.add(this.cartridge.object);
    car.solid.add(this.cartridge.can);
    (inside as Node).backgroundNode = mix(vec3(1), vec3(0.004, 0.0034, 0.0026), night);

    this.lights = new Lights();
    this.garage = new Garage(this.tier === "high" ? 16 : 8);
    scene.add(this.lights.object, this.garage.object, this.garage.sun);
    this.arena = new Arena(...((this.tier === "high" ? [9000, 420] : [3200, 190]) as [number, number]));
    scene.add(this.arena.object);
    this.model.add(this.flare.star);
    this.mirror();

    this.air = new Air(air, this.tier === "high" ? 1200 : 360);
    this.track = new Track();
    this.burst = new Burst(...((this.tier === "high" ? [44, 3] : [20, 1]) as [number, number]));
    this.model.add(this.air.object);
    scene.add(this.track.object, this.burst.object);

    const options = { samples: 4 };
    const taken = pass(scene, this.camera, options);
    const color = taken.getTextureNode("output");
    // A real lens on strong devices: what is not in focus melts, and very bright light bleeds a little.
    const seen: Node = this.tier === "high" ? dof(color, taken.getViewZNode(), this.focus, this.range, this.bokeh) : color;
    const light: Node = this.tier === "high" ? seen.rgb.add(bloom(seen, 0.06, 0.25, 1.4).rgb.mul(isDark)) : seen.rgb;
    const inner = pass(inside, this.camera, options).getTextureNode("output");
    this.plain = new THREE.RenderPipeline(this.renderer);
    this.plain.outputNode = this.finish(light);
    // The sheet of light: inside it you see through the car. Its two edges are thin and gold.
    const side = abs(screenUV.x.add(screenUV.y.sub(0.5).mul(0.16)).sub(this.scan));
    const within = step(side, 0.07);
    const edge = smoothstep(0.0016, 0.0008, abs(side.sub(0.07)));
    this.split = new THREE.RenderPipeline(this.renderer);
    this.split.outputNode = this.finish(mix(mix(light, inner.rgb, within), vec3(0.86, 0.55, 0.16), edge));
    for (const p of [this.plain, this.split]) p.outputColorTransform = false;
  }

  /** The dark floor is polished: it holds a soft, dim picture of the car, stronger the flatter you look at it. */
  private mirror(): void {
    const high = this.tier === "high";
    const mirror: Node = reflector({ resolutionScale: high ? 0.5 : 0.25, bounces: false });
    mirror.target.rotation.x = -Math.PI / 2;
    this.scene.add(mirror.target);
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const n: Node = m;
    n.colorNode = Fn(() => {
      const uneven = mx_noise_float(positionWorld.xz.mul(vec2(2.2, 5))).mul(0.0022);
      const grain = (TSL.fract as Node)((TSL.fract as Node)(TSL.screenCoordinate.x.mul(0.06711056).add(TSL.screenCoordinate.y.mul(0.00583715))).mul(52.9829189)).mul(6.283);
      const sum = vec3(0).toVar();
      const taps = high ? 16 : 5;
      const wide = this.rush.mul(0.018).add(0.0045);
      for (let i = 0; i < taps; i++) {
        const a = grain.add(i * 2.4);
        const r = Math.sqrt((i + 0.5) / taps);
        const at = vec2((TSL.cos as Node)(a).mul(0.6), (TSL.sin as Node)(a).mul(1.7)).mul(r).mul(wide).add(uneven);
        sum.addAssign(mirror.sample(mirror.uvNode.add(at)).rgb.sub(0.004).clamp(0, 1.5));
      }
      const flat = float(1).sub(abs(normalize(normalWorld).dot(positionViewDirection.transformDirection(TSL.cameraWorldMatrix)))).clamp(0, 1);
      return sum.div(taps).mul(flat.pow(3).mul(0.55).add(0.012)).mul(this.isDark).mul(this.gloss).mul(smoothstep(26, 7, positionWorld.xz.length()));
    })();
    void max;
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(120, 40), m);
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = 0.0003;
    floor.renderOrder = 1;
    this.scene.add(floor);
  }

  /**
   * From light to picture. Dark scenes get a film curve: a little more contrast around middle grey,
   * straight in the middle, and a soft shoulder so that hot gold turns pale instead of flat yellow.
   * The white floor is a printed page and is left alone.
   */
  private finish(color: Node): Node {
    return Fn(() => {
      const x = color.max(0).toVar();
      const y = x.div(0.18).pow(1.14).mul(0.18).toVar();
      const from = 0.5;
      const white = 9;
      const t = y.sub(from).div(1 - from).max(0);
      const film = mix(y, t.mul(t.div(white * white).add(1)).div(t.add(1)).min(1).mul(1 - from).add(from), step(from, y)).toVar();
      // Shadows lean a breath towards cold, so that the gold is the only warm thing.
      const l = luminance(film);
      const graded = film.mul(mix(vec3(0.93, 0.98, 1.1), vec3(1), smoothstep(0, 0.12, l)));
      const shown = renderOutput(vec4(mix(x.clamp(0, 1), graded.clamp(0, 1), this.isDark).mul(float(1).sub(this.black)), 1));
      const at = TSL.screenCoordinate.xy.floor() as Node;
      const n = (TSL.hash as Node)(at.x.add(at.y.mul(1973))).sub(0.5);
      return vec4(shown.rgb.add(n.mul(mix(1, 1.8, this.isDark)).div(255)), 1);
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
    this.lights.start(5);
    this.garage.set(true, 0.5, 1, true, 1);
    this.arena.set(1, true);
    this.flare.set(true, 0.5, 1, this.camera);
    this.lights.bars.visible = true;
    this.cartridge.set(true, 0.5);
    this.camera.position.set(-2, 1, 6);
    this.camera.lookAt(0, 0.3, 0);
    await this.renderer.compileAsync(this.scene, this.camera);
    await this.renderer.compileAsync(this.inside, this.camera);
    this.plain.render();
    this.split.render();
  }

  resize(force = false): void {
    const w = window.innerWidth;
    const h = window.innerHeight;
    // A phone's address bar changes the height all the time; ignore that.
    if (!force && w === this.width && Math.abs(h - this.height) < 120) return;
    this.width = w;
    this.height = h;
    // Film light is worked out for every pixel, so there is a limit to how many: big screens do not get slower ones.
    const most = Math.sqrt((this.tier === "high" ? 3.6e6 : 1.3e6) / (w * h));
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2, most) * this.ratio);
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
    let back = THREE.MathUtils.lerp(tall ? 1 + (1 - aspect) * 3.1 : Math.max(1, 1.62 / aspect), 1.74, lying);
    // The race shots stay close on a tall screen too: there the car may fill it.
    if (tall) back = THREE.MathUtils.lerp(back, 1.5, s.track);
    if (tall && s.start >= 0) back = 1.75;
    // In the opening every shot has its own reason to be framed: on a tall screen, keep that reason in the picture.
    if (tall && s.sweep !== null) back = 1.95;
    else if (tall && s.slit) back = 1.55;
    else if (tall && s.inside) back = s.door > 0 ? 1.3 : 2.5;
    this.look.set(...pose.t);
    this.camera.position.set(...pose.p).sub(this.look).multiplyScalar(back).add(this.look);
    const quiet = 1 - s.laid;
    this.camera.position.x += s.leanX * 0.2 * quiet;
    this.camera.position.y += s.leanY * 0.1 * quiet;
    this.camera.fov = pose.fov;
    // A person holds the camera: it breathes, and near a fast car it shakes.
    const drift = (k: number, f: number) => Math.sin(now * f + k * 7.1) * 0.6 + Math.sin(now * f * 2.3 + k * 3.7) * 0.4;
    const breath = this.calm ? 0 : 0.006 * quiet;
    this.look.x += drift(1, 0.55) * breath;
    this.look.y += drift(2, 0.42) * breath;
    if (s.shake && !this.calm) {
      this.look.y += drift(3, 41) * 0.007 * s.shake;
      this.look.z += drift(4, 33) * 0.006 * s.shake;
      this.camera.position.y += drift(5, 23) * 0.004 * s.shake;
    }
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
    this.lamp.intensity = 30 * pose.lamp * s.power;
    this.scene.environmentIntensity *= 0.25 + 0.75 * s.power;
    this.focus.value = this.camera.position.distanceTo(this.look) + pose.near;
    this.bokeh.value = pose.blur;

    // How far the world moves while the shutter is open: from the real movement, and never less than the run's own speed.
    const step = Math.abs(s.distance - this.went) / Math.max(dt, 1e-3);
    this.went = s.distance;
    const blur = Math.min(12, Math.max(step * 0.02, s.speed * 1.5)) * Math.min(1, s.track);
    this.rush.value = Math.min(1, blur / 4) * s.track;
    this.garage.set(s.garage, s.door, s.sun * s.power, s.inside, s.leak);
    this.arena.set(s.crowd * s.power, !this.calm);
    this.flare.set(s.sweep !== null, s.sweep ?? -1, s.flash, this.camera);
    this.model.position.x = s.roll;
    if (s.slit) this.lights.slit(s.slit);
    else if (s.start >= 0) this.lights.start(s.start * s.power);
    else if (s.track > 0.01) this.lights.passing(s.distance, blur, s.track);
    else this.lights.single(s.lampX, s.lampY, s.alone * s.power);
    this.black.value = s.black;
    night.value = (s.wipe > 0.5 ? s.next : s.floor) > 0.5 ? 1 : 0;
    this.hand.set(s.held, s.open, s.gone, s.gone < 6);
    this.cartridge.set(s.apart < 0.01, s.pin);

    whole.value = 1 - s.apart;
    spin.value = THREE.MathUtils.smoothstep(s.speed, 0.12, 0.5);
    this.car.arrange(s.apart, s.laid, s.apart * 0.42, s.distance - s.roll);
    const { solid, ink } = this.car;
    for (const g of [solid, ink]) {
      g.position.set(s.charge ? Math.sin(now * 80) * 0.003 * s.charge : -s.lift * 1.2, s.lift + s.held, 0);
      g.rotation.z = s.lift ? -Math.min(0.32, s.lift * 0.2) : 0;
    }
    this.under.value = 0.92 * (1 - Math.min(1, (s.apart + s.lift + s.held) * 3.2));

    this.air.object.visible = s.air > 0.002;
    this.air.show.value = s.air;
    this.air.wing.value = s.wing;
    this.air.beat.value = s.beat;
    this.gloss.value = 1 - 0.7 * s.air * (1 - s.wing); // hundreds of thin lines would only make a noisy mirror
    this.air.dark.value = (s.wipe > 0.5 ? s.next : s.floor) > 0.5 ? 1 : 0;
    if (s.touch > 0) {
      this.ray.setFromCamera(this.point, this.camera);
      if (!this.ray.ray.intersectPlane(this.plane, this.air.hand.value)) this.air.hand.value.set(0, -9, 0);
      // Close to the car the hand also shows the pressure on it.
      this.car.solid.updateMatrixWorld();
      const hit = this.ray.intersectObject(this.car.solid, true)[0];
      const w = touch.value as THREE.Vector4;
      if (hit) w.set(hit.point.x, hit.point.y, hit.point.z, w.w);
      w.w += ((hit ? 1 : 0) - w.w) * (1 - Math.exp(-dt * 6));
    } else {
      this.air.hand.value.set(0, -9, 0);
      (touch.value as THREE.Vector4).w = 0;
    }
    this.air.clock.value = now * 0.5;
    this.air.pixel.value = (2 * Math.tan((pose.fov * Math.PI) / 360)) / (h * this.renderer.getPixelRatio());
    this.track.set(s.distance, s.speed, s.track, blur);
    this.burst.set(s.burst);

    if (this.decal) this.decal.visible = s.decal > 0.01;
    this.scan.value = s.scan;
    (s.scan > -0.1 && s.scan < 1.1 ? this.split : this.plain).render();
  }

  /** The pointer, 0 to 1 from the top left. */
  aim(x: number, y: number): void {
    this.point.set(x * 2 - 1, 1 - y * 2);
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
