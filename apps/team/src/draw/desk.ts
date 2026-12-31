import * as THREE from "three";
import { DecalGeometry } from "three/addons/geometries/DecalGeometry.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import eye from "../../content/desk.json";
import places from "../../content/places.json";

/**
 * The hand puts the car on the desk: live, with the models and the movement of film C (cinema/live.py). The desk behind
 * it is one picture from the same place, and the gold mirrors that same room. All lengths are metres, in real size.
 */
const FRAMES = 90, FPS = 24, DOWN = 1.3, FRONT = 0.04825, GONE = 70; // the front axle, from the nose
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (x: number) => { const u = clamp(x); return u * u * (3 - 2 * u); };
const mm = (x: number, y: number, z: number) => new THREE.Vector3(x / 1000, z / 1000, -y / 1000); // from the film's places

function look(name: string): THREE.MeshStandardMaterial {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, metalness: 0, roughness: 0.6 });
  if (name.startsWith("wheel")) (m.color.setRGB(1, 1, 1), (m.roughness = 0.55));
  else if (name === "halo") (m.color.setRGB(0.006, 0.006, 0.007), (m.roughness = 0.4));
  else if (/^(bearing|axle|ballast)/.test(name)) (m.color.setRGB(0.6, 0.6, 0.62), (m.metalness = 1), (m.roughness = 0.4), (m.envMapIntensity = 0.7));
  else if (/^(tube|tether)/.test(name)) m.color.setRGB(0.7, 0.7, 0.67);
  else (m.color.setRGB(1, 0.5, 0.13), (m.metalness = 1), (m.roughness = 0.12), (m.envMapIntensity = 1.6));
  return m;
}

export class Desk {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera();
  /** How far the visitor has turned the car, and where it wants to be. */
  yaw = 0;
  goal = 0;
  private frame = -1;
  private hang = new THREE.Group(); // the front axle: the car nods about it
  private turn = new THREE.Group(); // the middle of the car: the visitor turns it there
  private under: THREE.Mesh;
  private mixer: THREE.AnimationMixer;
  private first = 0;
  private arm: THREE.Object3D;
  readonly name: THREE.CanvasTexture;

  private constructor(car: THREE.Group, arm: { scene: THREE.Group; animations: THREE.AnimationClip[] }, room: THREE.Texture, plate: HTMLCanvasElement) {
    this.scene.environment = room;
    this.arm = arm.scene;
    // The camera of the film. Its lens is as wide as the sensor, so its height follows from the picture.
    this.camera.matrixAutoUpdate = false;
    const m = new THREE.Matrix4().fromArray(eye.matrix as unknown as THREE.Matrix4Tuple).transpose();
    const up = new THREE.Matrix4().makeRotationX(-Math.PI / 2);
    m.premultiply(up);
    m.setPosition(new THREE.Vector3().setFromMatrixPosition(m).divideScalar(25));
    this.camera.matrix.copy(m);
    this.camera.updateMatrixWorld(true);
    Object.assign(this.camera, { fov: THREE.MathUtils.radToDeg(2 * Math.atan(eye.sensor / 2.353 / 2 / eye.lens)), aspect: 2.353, near: 0.03, far: 5 });
    this.camera.updateProjectionMatrix();

    car.scale.setScalar(0.1);
    car.position.x = -FRONT;
    const middle = 0.054;
    this.turn.position.x = middle;
    car.position.x -= middle;
    this.turn.add(car);
    this.hang.add(this.turn);
    this.scene.add(this.hang, arm.scene);
    let body: THREE.Mesh | undefined;
    car.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const name = o.name || o.parent?.name || "";
      const m = (o.material = look(name));
      if (name.startsWith("wheel")) wheel(o, m);
      o.castShadow = true;
      if (name === "body") body = o;
    });
    arm.scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.castShadow = true;
      o.frustumCulled = false;
      (o.material as THREE.MeshStandardMaterial).envMapIntensity = 0.5;
    });
    this.mixer = new THREE.AnimationMixer(arm.scene);
    const clip = arm.animations[0];
    if (clip) {
      this.first = Math.min(...clip.tracks.map((t) => t.times[0]));
      const a = this.mixer.clipAction(clip);
      a.setLoop(THREE.LoopOnce, 1);
      a.clampWhenFinished = true;
      a.play();
    }

    // The lamp over the desk: only for the shadow, its light is in the room already.
    const sun = new THREE.DirectionalLight(0xffc27a, 1.5);
    sun.position.copy(mm(-150, -90, 420));
    sun.target.position.copy(mm(60, -20, 0));
    sun.castShadow = true;
    sun.shadow.mapSize.set(1024, 1024);
    sun.shadow.radius = 5;
    sun.shadow.bias = -0.0004;
    Object.assign(sun.shadow.camera, { left: -0.22, right: 0.22, top: 0.22, bottom: -0.22, near: 0.05, far: 0.8 });
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.8).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0.86 }));
    ground.position.y = 0.0004;
    ground.receiveShadow = true;
    // Where it stands no light comes at all.
    const spot = document.createElement("canvas");
    spot.width = spot.height = 128;
    const g = spot.getContext("2d") as CanvasRenderingContext2D;
    const fade = g.createRadialGradient(64, 64, 8, 64, 64, 64);
    fade.addColorStop(0, "rgba(0,0,0,.95)");
    fade.addColorStop(0.55, "rgba(0,0,0,.6)");
    fade.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = fade;
    g.fillRect(0, 0, 128, 128);
    this.under = new THREE.Mesh(new THREE.PlaneGeometry(0.235, 0.098).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(spot), transparent: true, depthWrite: false, toneMapped: false }));
    this.under.position.set(middle, 0.0006, 0);
    this.scene.add(sun, sun.target, ground, this.under);

    // The name of a visitor, laid on the side of the car where the film leaves room for it.
    this.name = new THREE.CanvasTexture(plate);
    this.name.colorSpace = THREE.SRGBColorSpace;
    this.name.anisotropy = 4;
    this.pose(FRAMES);
    this.scene.updateMatrixWorld(true);
    if (body) {
      const ray = new THREE.Raycaster();
      const [a, b, c, d] = places.plate;
      const hit = (x: number, y: number) => (ray.setFromCamera(new THREE.Vector2(x * 2 - 1, 1 - y * 2), this.camera), ray.intersectObject(body as THREE.Mesh, false)[0]);
      const mid = hit((a[0] + b[0] + c[0] + d[0]) / 4, (a[1] + b[1] + c[1] + d[1]) / 4);
      const left = hit((a[0] + d[0]) / 2, (a[1] + d[1]) / 2), right = hit((b[0] + c[0]) / 2, (b[1] + c[1]) / 2);
      if (mid?.face) {
        const long = left && right ? left.point.distanceTo(right.point) : 0.04;
        const out = mid.face.normal.clone().transformDirection(body.matrixWorld);
        const face = new THREE.Object3D();
        face.position.copy(mid.point);
        face.lookAt(mid.point.clone().add(out));
        const shape = new DecalGeometry(body, mid.point, face.rotation, new THREE.Vector3(long, (long * plate.height) / plate.width, 0.012));
        const sign = new THREE.Mesh(shape, new THREE.MeshBasicMaterial({ map: this.name, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, toneMapped: false }));
        sign.applyMatrix4(this.turn.matrixWorld.clone().invert());
        this.turn.add(sign);
      }
    }
    this.frame = -1;
  }

  static async load(base: string, gl: THREE.WebGLRenderer, plate: HTMLCanvasElement): Promise<Desk> {
    const models = new GLTFLoader();
    models.setMeshoptDecoder(MeshoptDecoder);
    const [car, arm, light] = await Promise.all([models.loadAsync(`${base}film/car.glb`), models.loadAsync(`${base}desk/arm.glb`), new HDRLoader().loadAsync(`${base}desk/room.hdr`)]);
    light.mapping = THREE.EquirectangularReflectionMapping;
    const make = new THREE.PMREMGenerator(gl);
    const room = make.fromEquirectangular(light).texture;
    light.dispose();
    make.dispose();
    return new Desk(car.scene, arm, room, plate);
  }

  private pose(f: number): void {
    const s = f / FPS, u = clamp(s / DOWN), e = u * u * u * (u * (6 * u - 15) + 10);
    const high = 0.092 * (1 - e);
    this.hang.position.y = high;
    this.hang.rotation.z = THREE.MathUtils.degToRad(6.5) * (1 - smooth((s - 0.55) / (DOWN - 0.45)));
    this.mixer.setTime(this.first + s);
    this.arm.visible = f < GONE;
    this.arm.position.y = 0.2 * smooth((f - 60) / (GONE - 60)); // its end at the shoulder is never seen
    (this.under.material as THREE.MeshBasicMaterial).opacity = (1 - high / 0.092) ** 3;
  }

  /** Moves everything to where the scroll wants it. Says whether anything has changed. */
  move(p: number, dt: number): boolean {
    const want = clamp(p / 0.72) * FRAMES;
    if (want < 60) this.goal = 0; // while it is held nobody else turns it
    const turned = Math.abs(this.goal - this.yaw) > 0.0005;
    if (Math.abs(want - this.frame) < 0.01 && !turned) return false;
    this.yaw = turned ? this.yaw + (this.goal - this.yaw) * (1 - Math.exp(-dt * 9)) : this.goal;
    this.turn.rotation.y = this.under.rotation.y = this.yaw;
    this.pose((this.frame = want));
    return true;
  }
}

/** Rubber outside, a turned cover of dark metal inside, drawn by how far a point is from the axle. */
function wheel(o: THREE.Mesh, m: THREE.MeshStandardMaterial): void {
  o.geometry.computeBoundingBox();
  const box = o.geometry.boundingBox as THREE.Box3, c = box.getCenter(new THREE.Vector3()), r = (box.max.x - box.min.x) / 2;
  m.onBeforeCompile = (s) => {
    s.uniforms.hub = { value: new THREE.Vector3(c.x, c.y, r) };
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nuniform vec3 hub; varying vec2 vHub;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvHub = (position.xy - hub.xy) / hub.z;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec2 vHub;")
      .replace("#include <color_fragment>", `#include <color_fragment>
        float far = length(vHub), soft = fwidth(far) + 0.004, cover = 1.0 - smoothstep(0.70 - soft, 0.70 + soft, far);
        float ring = smoothstep(0.03 + soft, 0.0, abs(far - 0.70)) + 0.6 * smoothstep(0.02 + soft, 0.0, abs(far - 0.40));
        diffuseColor.rgb *= mix(vec3(0.016), vec3(0.075, 0.072, 0.068), cover) * (1.0 - 0.8 * ring);`)
      .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\nroughnessFactor = mix(0.72, 0.36, cover);")
      .replace("#include <metalnessmap_fragment>", "#include <metalnessmap_fragment>\nmetalnessFactor = 0.5 * cover;");
  };
}
