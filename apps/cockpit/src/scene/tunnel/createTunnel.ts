import * as THREE from "three/webgpu";
import {
  abs,
  attribute,
  float,
  Fn,
  length,
  max,
  mix,
  normalView,
  pass,
  positionView,
  saturation,
  screenUV,
  smoothstep,
  uniform,
  vec2,
  vec3,
  vec4,
  cross,
  modelViewMatrix,
  cameraProjectionMatrix,
  fract,
  dot,
  normalize,
} from "three/tsl";
import { bloom } from "three/examples/jsm/tsl/display/BloomNode.js";
import { ao } from "three/examples/jsm/tsl/display/GTAONode.js";
import type { VelocityMeta, VizMeta } from "@/lib/api/viz";
import { readF32, readU32, readU8 } from "@/lib/vizBinary";
import { type CadCar, loadCadCar } from "../cadCar";
import { carMaterial } from "../carLook";
import { partKind } from "../partKind";
import { smoothNormals } from "../smoothNormals";
import { createStage, type Stage } from "../stage";
import { studioEnvironment } from "../studioLight";
import { pressureColors, speedColor } from "./colors";
import { wakeCloud } from "./cloud";
import { type FlowField, flowField, type Point, traceStreamline } from "./flowField";
import { flowVisPaint } from "./flowVis";
import { PLANE_FIELDS, type PlaneAxis, type PlaneField, scanPlane } from "./plane";
import { tunnelRoom } from "./room";
import { MAX_NOZZLES, smokeSystem } from "./smoke";

export type TunnelView = "hero" | "side" | "front" | "top" | "wake" | "nose";
export type RakeShape = "wand" | "rake" | "curtain" | "grid";

export interface TunnelSettings {
  smoke: boolean;
  smokeAmount: number;
  smokeBySpeed: boolean;
  streamlines: boolean;
  pressure: boolean;
  vortices: boolean;
  /** The wake drawn as a cloud of lost energy. */
  cloud: boolean;
  /** Flow-vis paint on the car. */
  paint: boolean;
  /** One slice through the air. `planeAt` is 0 to 1 along its axis; negative sweeps on its own. */
  plane: boolean;
  planeAxis: PlaneAxis;
  planeField: PlaneField;
  planeAt: number;
  /** Plain dark room and a chart-like slice, for reading values instead of enjoying the view. */
  lab: boolean;
  rake: RakeShape;
  /** Rake offset from the centreline and height, in metres. */
  rakeY: number;
  rakeZ: number;
  /** Seconds the air needs to pass one car length on screen. */
  slowdown: number;
  paused: boolean;
}

export interface TunnelInput {
  viz: VizMeta;
  bin: ArrayBuffer;
  velocity: VelocityMeta;
  velocityData: ArrayBuffer;
  /** Display mesh of the same car, when the design is still in the library. */
  cadUrl: string | null;
}

export interface Probe {
  on: "car" | "air";
  /** Static pressure coefficient. */
  cp: number;
  /** Air speed over free-stream speed; absent on the skin, where the air stands still. */
  speed?: number;
  /** Engineering position in metres: from the nose, left of centre, above the track. */
  at: Point;
}

export interface Tunnel {
  backend: Stage["backend"];
  apply: (settings: TunnelSettings) => void;
  view: (view: TunnelView, seconds?: number) => void;
  /** Shows the difference to another run on the slice, or null for this run alone. */
  against: (other: { velocity: VelocityMeta; velocityData: ArrayBuffer } | null) => void;
  /** What the air or the skin reads under a point of the page. */
  probe: (clientX: number, clientY: number) => Probe | null;
  snapshot: () => Promise<Blob | null>;
  dispose: () => void;
}

const END_X = 1.25;
const RAKE_X = -0.19;
const SMOKE_LAYER = 1;
const DARK = new THREE.Color("#050506");
const LAB = new THREE.Color("#33383e");

function rakeNozzles(shape: RakeShape, y: number, z: number): Point[] {
  const points: Point[] = [];
  if (shape === "wand") for (let i = 0; i < 6; i++) points.push([RAKE_X, y, z + (i - 2.5) * 0.004]);
  if (shape === "rake")
    for (let i = 0; i < 22; i++) points.push([RAKE_X, y, 0.004 + i * 0.0042 + (z - 0.03) * 0.5]);
  if (shape === "curtain")
    for (let i = 0; i < 40; i++) points.push([RAKE_X, y + (i - 19.5) * 0.0042, z]);
  if (shape === "grid")
    for (let row = 0; row < 5; row++)
      for (let i = 0; i < 12; i++)
        points.push([
          RAKE_X,
          y + (i - 5.5) * 0.0105,
          Math.max(0.003, 0.006 + row * 0.015 + (z - 0.03) * 0.5),
        ]);
  return points.map(([px, py, pz]) => [px, py, Math.max(0.002, pz)] as Point).slice(0, MAX_NOZZLES);
}

function carMeshes(input: TunnelInput, pressure: { value: number }, primer: { value: number }) {
  const layer = input.viz.layers.surface;
  const positions = readF32(input.bin, layer.positions);
  const indices = readU32(input.bin, layer.indices);
  const cp = readF32(input.bin, layer.scalar);
  const groupIds = layer.group ? readU8(input.bin, layer.group) : null;
  const names = layer.groups ?? ["body"];
  const extent = Math.max(Math.abs(layer.range[0]), Math.abs(layer.range[1]), 1e-6);
  const colors = pressureColors(cp, extent);
  const faces: number[][] = names.map(() => []);
  for (let i = 0; i < indices.length; i += 3) {
    const id = groupIds?.[indices[i]] ?? 0;
    faces[id]?.push(indices[i], indices[i + 1], indices[i + 2]);
  }
  const car = new THREE.Group();
  names.forEach((name, id) => {
    if (!faces[id].length) return;
    const shared = new THREE.BufferGeometry();
    shared.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    shared.setAttribute("cpColor", new THREE.BufferAttribute(colors, 3));
    shared.setAttribute("cp", new THREE.BufferAttribute(cp, 1));
    shared.setIndex(faces[id]);
    const geometry = smoothNormals(shared, 1);
    const material = carMaterial(partKind(name));
    material.side = THREE.DoubleSide;
    const mixIn = pressure as unknown as THREE.Node<"float">;
    const paint = material.colorNode ?? vec3(material.color.r, material.color.g, material.color.b);
    // Teams spray a car matt black before flow-vis, so the streaks stand out.
    const black = primer as unknown as THREE.Node<"float">;
    material.colorNode = mix(
      mix(paint as THREE.Node<"vec3">, vec3(0.012), black),
      attribute<"vec3">("cpColor", "vec3").mul(0.7),
      mixIn,
    );
    material.emissiveNode = attribute<"vec3">("cpColor", "vec3").mul(mixIn).mul(0.4);
    material.clearcoatNode = float(material.clearcoat).mul(float(1).sub(max(mixIn, black)));
    material.metalnessNode = float(material.metalness).mul(float(1).sub(max(mixIn, black)));
    const mesh = new THREE.Mesh(geometry, material);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    car.add(mesh);
  });
  return car;
}

/** Solved Cp where a ray met the skin, blended between the three corners of the face. */
function skinCp(hit: THREE.Intersection): number | null {
  if (!(hit.object instanceof THREE.Mesh) || !hit.face) return null;
  const cp = hit.object.geometry.getAttribute("cp");
  const position = hit.object.geometry.getAttribute("position");
  const corners = [hit.face.a, hit.face.b, hit.face.c];
  const [a, b, c] = corners.map((i) => new THREE.Vector3().fromBufferAttribute(position, i));
  const share = THREE.Triangle.getBarycoord(
    hit.object.worldToLocal(hit.point.clone()),
    a,
    b,
    c,
    new THREE.Vector3(),
  );
  if (!share) return null;
  return (
    share.x * cp.getX(corners[0]) + share.y * cp.getX(corners[1]) + share.z * cp.getX(corners[2])
  );
}

function vortexMesh(input: TunnelInput): THREE.Mesh | null {
  const layer = input.viz.layers.vortices;
  if (!layer) return null;
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute(
    "position",
    new THREE.BufferAttribute(readF32(input.bin, layer.positions), 3),
  );
  geometry.setAttribute("speed", new THREE.BufferAttribute(readF32(input.bin, layer.scalar), 1));
  geometry.setIndex(new THREE.BufferAttribute(readU32(input.bin, layer.indices), 1));
  geometry.computeVertexNormals();
  const material = new THREE.MeshStandardNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    roughness: 0.25,
  });
  const facing = abs(dot(normalize(normalView), normalize(positionView.negate())));
  const rim = float(1).sub(facing).pow(1.6);
  const tint = speedColor(attribute<"float">("speed", "float"));
  material.colorNode = tint.mul(0.5);
  material.emissiveNode = tint.mul(rim.mul(0.9).add(0.06));
  material.opacityNode = rim.mul(0.75).add(0.1);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.renderOrder = 6;
  return mesh;
}

/** Camera-facing ribbons along the solved streamlines, with light running at the local air speed. */
function ribbonMaterial(clock: ReturnType<typeof uniform<"float", number>>) {
  const material = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
  });
  const info = attribute<"vec4">("info", "vec4"); // side, travel time, speed, offset
  const tangent = attribute<"vec3">("tangent3", "vec3");
  material.vertexNode = Fn(() => {
    const view = modelViewMatrix.mul(vec4(attribute<"vec3">("position", "vec3"), 1)).toVar();
    const along = modelViewMatrix.mul(vec4(tangent, 0)).xyz;
    const across = normalize(cross(along, view.xyz));
    view.xyz.addAssign(across.mul(info.x).mul(0.00085));
    return cameraProjectionMatrix.mul(view);
  })();
  const pulse = fract(info.y.sub(clock).mul(2.2).add(info.w));
  const head = smoothstep(0.55, 1, pulse);
  const edge = smoothstep(1, 0.2, abs(info.x));
  material.colorNode = speedColor(info.z).mul(head.mul(1.6).add(0.55));
  material.opacityNode = edge.mul(head.mul(0.75).add(0.28));
  return material;
}

export async function createTunnel(canvas: HTMLCanvasElement, input: TunnelInput): Promise<Tunnel> {
  const stage = await createStage(canvas);
  const { renderer, scene, camera, controls } = stage;
  const field = flowField(input.velocity, input.velocityData);
  const car = input.viz.car;
  scene.background = DARK;
  scene.fog = new THREE.Fog("#07090b", 1.6, 4.2);
  renderer.toneMappingExposure = 0.8;

  scene.environment = studioEnvironment(renderer, [
    { position: [0, 4, 0.8], size: [7, 0.7], intensity: 9 },
    { position: [0, 4, -0.8], size: [7, 0.7], intensity: 9 },
    { position: [0, 1.6, -5], size: [9, 0.35], intensity: 5, color: "#dfe9ff" },
    { position: [-5, 1, 0], size: [3, 2], intensity: 1.2, color: "#9fc3e6" },
    { position: [4, 1.2, 4], size: [2.5, 2.5], intensity: 0.8, color: "#ffe9d0" },
  ]);
  scene.environmentIntensity = 0.5;

  const key = new THREE.SpotLight("#f4f7ff", 2.6, 4, 0.62, 0.7, 1.4);
  key.position.set(0.22, 0.62, 0.26);
  key.target.position.set(0.11, 0, 0);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.near = 0.1;
  key.shadow.camera.far = 1.6;
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.0012;
  key.shadow.radius = 5;
  // The car stands still and round wheels cast the same shadow at any angle: draw it on change only.
  key.shadow.autoUpdate = false;
  key.shadow.needsUpdate = true;
  const rim = new THREE.SpotLight("#bcd4ff", 1.6, 4, 0.7, 0.9, 1.4);
  rim.position.set(0.9, 0.5, -0.42);
  rim.target.position.set(0.1, 0.02, 0);
  scene.add(
    key,
    key.target,
    rim,
    rim.target,
    new THREE.HemisphereLight("#cfe0f5", "#0a0b0d", 0.12),
  );

  const travelled = uniform(0);
  const room = tunnelRoom(travelled);
  scene.add(room.group);

  // Engineering axes (x downstream, y left, z up) turned once into the stage's y-up frame.
  const model = new THREE.Group();
  model.rotation.x = -Math.PI / 2;
  scene.add(model);
  const pressure = uniform(0);
  const primer = uniform(0);
  // Paint is shown on the clean CAD; pressure on the surface the solver used, where it is defined.
  let solved: THREE.Group | null = null;
  const showSolved = () => {
    solved ??= carMeshes(input, pressure, primer);
    model.add(solved);
  };
  let cad: CadCar | null = null;
  if (input.cadUrl) {
    cad = await loadCadCar(input.cadUrl).catch(() => null);
    if (cad) model.add(cad.object);
  }
  if (!cad) showSolved();
  const vortices = vortexMesh(input);
  if (vortices) model.add(vortices);
  const oil = flowVisPaint(input.viz, input.bin);
  if (oil) model.add(oil);
  const smoke = smokeSystem(field, 60_000, END_X);
  model.add(smoke.object);
  // The floor blurs its mirror image, so drawing every puff twice bought almost nothing.
  room.reflect(camera);
  smoke.object.layers.set(SMOKE_LAYER);
  camera.layers.enable(SMOKE_LAYER);

  // The rake itself: a slim aerofoil strut that follows the nozzles.
  const strut = new THREE.Mesh(
    new THREE.CylinderGeometry(0.0022, 0.0022, 1, 20),
    new THREE.MeshStandardNodeMaterial({ color: "#c9ced3", metalness: 1, roughness: 0.28 }),
  );
  strut.scale.z = 0.4;
  strut.castShadow = true;
  scene.add(strut);

  const flowClock = uniform(0);
  const ribbons = new THREE.Mesh(new THREE.BufferGeometry(), ribbonMaterial(flowClock));
  ribbons.frustumCulled = false;
  ribbons.renderOrder = 8;
  model.add(ribbons);

  const plane = scanPlane(field);
  model.add(plane.mesh);

  // The lab: no room, no reflections, just a measured floor. Cheaper to draw and easier to read.
  const lab = new THREE.GridHelper(1.6, 32, "#6a727b", "#4b5158");
  lab.position.set(0.3, -0.0004, 0);
  scene.add(lab);

  const pipeline = new THREE.RenderPipeline(renderer);
  const scenePass = pass(scene, camera, { samples: 4 });
  const beauty = scenePass.getTextureNode("output");
  // Normals come from depth: smoke writes no depth, so it cannot disturb the contact shadows.
  const occlusion = ao(
    scenePass.getTextureNode("depth"),
    null as unknown as THREE.Node<"vec3">,
    camera,
  );
  occlusion.resolutionScale = 0.5;
  occlusion.radius.value = 0.035;
  occlusion.scale.value = 1.15;
  occlusion.thickness.value = 0.02;
  const shaded = beauty.rgb.mul(mix(float(0.25), float(1), occlusion.getTextureNode().r));
  const glow = bloom(beauty, 0.32, 0.55, 0.85);
  const vignette = smoothstep(1.05, 0.35, length(screenUV.sub(vec2(0.5, 0.52)).mul(vec2(1.05, 1))));
  // Grade: a little contrast around middle grey and more colour, which AgX otherwise mutes.
  const cloud = wakeCloud(field, scenePass.getTextureNode("depth"), camera);
  const mist = cloud.picture;
  const lit = shaded
    .mul(mist.a)
    .add(mist.rgb)
    .add(glow.rgb)
    .mul(mix(float(0.5), float(1), vignette));
  const graded = saturation(lit.div(0.18).max(0.0001).pow(1.22).mul(0.18), 1.22);
  pipeline.outputNode = vec4(graded, 1);

  controls.minDistance = 0.09;
  controls.maxDistance = 1.15;
  controls.maxPolarAngle = Math.PI / 2 - 0.02;
  camera.fov = 28;
  camera.updateProjectionMatrix();
  const L = car.length_m;
  const views: Record<TunnelView, { p: Point; t: Point }> = {
    hero: { p: [-0.17, 0.088, 0.33], t: [L * 0.66, 0.034, 0] },
    side: { p: [L * 0.62, 0.06, 0.62], t: [L * 0.62, 0.04, 0] },
    front: { p: [-0.5, 0.1, 0.17], t: [L * 0.5, 0.028, 0] },
    top: { p: [L * 0.6, 0.58, 0.02], t: [L * 0.6, 0, 0] },
    wake: { p: [0.62, 0.16, 0.3], t: [L * 0.85, 0.03, 0] },
    nose: { p: [-0.1, 0.05, 0.16], t: [0.035, 0.018, 0] },
  };
  const view = (name: TunnelView, seconds = 1.6) => {
    const { p, t } = views[name];
    stage.flyTo(new THREE.Vector3(...p), new THREE.Vector3(...t), seconds);
  };
  view("hero", 0);

  let settings: TunnelSettings | null = null;
  let cloudGoal = 0;
  const axisIndex = { x: 0, y: 1, z: 2 };
  let rakeKey = "";
  let previous: FlowField | null = null;
  const apply = (next: TunnelSettings) => {
    settings = next;
    stage.redraw();
    if ((next.pressure || next.paint) && !solved) showSolved();
    if (oil) oil.visible = next.paint;
    primer.value = next.paint && !next.pressure ? 1 : 0;
    room.group.visible = !next.lab;
    lab.visible = next.lab;
    glow.strength.value = next.lab ? 0.05 : next.paint ? 0.16 : 0.32;
    scene.background = next.lab ? LAB : DARK;
    scene.environmentIntensity = next.lab ? 0.8 : 0.5;
    strut.visible = !next.lab && next.smoke;
    cloudGoal = next.cloud ? 1 : 0;
    plane.which.value = PLANE_FIELDS.indexOf(next.planeField);
    plane.laser.value = next.lab ? 0 : 1;
    smoke.object.visible = next.smoke;
    smoke.uniforms.amount.value = next.smokeAmount;
    smoke.uniforms.bySpeed.value = next.smokeBySpeed ? 1 : 0;
    ribbons.visible = next.streamlines;
    plane.mesh.visible = next.plane;
    if (vortices) vortices.visible = next.vortices;
    const rakeChanged = `${next.rake}|${next.rakeY}|${next.rakeZ}`;
    if (rakeChanged === rakeKey) return;
    rakeKey = rakeChanged;
    const nozzles = rakeNozzles(next.rake, next.rakeY, next.rakeZ);
    smoke.setNozzles(nozzles);
    const top = Math.max(...nozzles.map((n) => n[2]));
    strut.scale.y = top + 0.006;
    key.shadow.needsUpdate = true;
    strut.position.set(RAKE_X - 0.003, (top + 0.006) / 2, -next.rakeY);
    ribbons.geometry.dispose();
    ribbons.geometry = ribbonGeometry(nozzles.map((seed) => traceStreamline(field, seed, END_X)));
  };

  stage.start(
    (dt, elapsed) => {
      if (!settings) return false;
      const speed = settings.paused ? 0 : L / settings.slowdown;
      const metres = speed * dt;
      travelled.value += metres;
      flowClock.value += metres;
      room.update(dt, speed);
      pressure.value += ((settings.pressure ? 1 : 0) - pressure.value) * Math.min(1, dt * 5);
      if (cad) {
        const painted = pressure.value < 0.02 && !settings.paint;
        cad.object.visible = painted;
        if (solved) solved.visible = !painted;
        cad.roll(-travelled.value);
      }
      if (settings.plane) {
        const n = axisIndex[settings.planeAxis];
        // The sweep starts at the nose and runs into the wake, slowing at each end.
        const sweep = 0.5 - 0.5 * Math.cos(elapsed * 0.4);
        const share =
          settings.planeAt >= 0 ? settings.planeAt : n === 0 ? 0.2 + 0.5 * sweep : sweep;
        plane.place(settings.planeAxis, field.origin[n] + share * field.span[n]);
      }
      if (settings.smoke && metres > 0) smoke.advance(renderer, metres);
      const fading =
        Math.abs((settings.pressure ? 1 : 0) - pressure.value) > 0.002 ||
        Math.abs(cloudGoal - cloud.amount.value) > 0.002;
      cloud.amount.value += (cloudGoal - cloud.amount.value) * Math.min(1, dt * 4);
      // Air that nothing shows does not need drawing again and again.
      const flowing = metres > 0 && (settings.smoke || settings.streamlines || !settings.lab);
      return flowing || fading || (settings.plane && settings.planeAt < 0);
    },
    () => pipeline.render(),
    30,
  );

  return {
    backend: stage.backend,
    apply,
    view,
    against(other) {
      previous?.texture.dispose();
      previous?.pressure.dispose();
      previous = other ? flowField(other.velocity, other.velocityData) : null;
      plane.against(previous);
      stage.redraw();
    },
    probe(clientX, clientY) {
      const box = canvas.getBoundingClientRect();
      const pointer = new THREE.Vector2(
        ((clientX - box.left) / box.width) * 2 - 1,
        1 - ((clientY - box.top) / box.height) * 2,
      );
      const ray = new THREE.Raycaster();
      ray.setFromCamera(pointer, camera);
      solved ??= carMeshes(input, pressure, primer);
      if (!solved.parent) {
        solved.visible = false;
        model.add(solved);
      }
      solved.updateWorldMatrix(true, true);
      const [skin] = ray.intersectObject(solved, true);
      const [air] = settings?.plane ? ray.intersectObject(plane.mesh) : [];
      const hit = air && (!skin || air.distance < skin.distance) ? air : skin;
      if (!hit) return null;
      const local = model.worldToLocal(hit.point.clone());
      const at: Point = [local.x, local.y, local.z];
      if (hit === skin) {
        const cp = skinCp(skin);
        return cp === null ? null : { on: "car", cp, at };
      }
      const here = field.sample(...at);
      if (here.valid < 0.5) return null;
      return { on: "air", cp: field.cp(...at), speed: Math.hypot(here.u, here.v, here.w), at };
    },
    snapshot: () => {
      pipeline.render();
      return new Promise((resolve) => canvas.toBlob(resolve));
    },
    dispose() {
      room.dispose();
      cad?.dispose();
      field.texture.dispose();
      field.pressure.dispose();
      previous?.texture.dispose();
      previous?.pressure.dispose();
      scene.environment?.dispose();
      pipeline.dispose();
      stage.dispose();
    },
  };
}

function ribbonGeometry(lines: ReturnType<typeof traceStreamline>[]): THREE.BufferGeometry {
  const position: number[] = [];
  const tangent: number[] = [];
  const info: number[] = [];
  const index: number[] = [];
  lines.forEach((line, which) => {
    const n = line.points.length;
    if (n < 2) return;
    const start = position.length / 3;
    line.points.forEach((point, i) => {
      const a = line.points[Math.max(0, i - 1)];
      const b = line.points[Math.min(n - 1, i + 1)];
      for (const side of [-1, 1]) {
        position.push(...point);
        tangent.push(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
        info.push(side, line.time[i], line.speed[i], (which * 0.618) % 1);
      }
      if (i < n - 1) {
        const k = start + 2 * i;
        index.push(k, k + 1, k + 2, k + 1, k + 3, k + 2);
      }
    });
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
  geometry.setAttribute("tangent3", new THREE.Float32BufferAttribute(tangent, 3));
  geometry.setAttribute("info", new THREE.Float32BufferAttribute(info, 4));
  geometry.setIndex(index);
  return geometry;
}
