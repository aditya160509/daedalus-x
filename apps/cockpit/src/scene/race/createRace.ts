import * as THREE from "three/webgpu";
import {
  float,
  instanceIndex,
  length,
  mix,
  normalView,
  output,
  pass,
  positionView,
  saturation,
  screenUV,
  smoothstep,
  uniform,
  uniformArray,
  uv,
  vec2,
  vec3,
  vec4,
} from "three/tsl";
import { bloom } from "three/examples/jsm/tsl/display/BloomNode.js";
import { finishTime, velocityAt } from "@/components/race/raceMath";
import { positionAt, type RaceTrace } from "@/components/race/useRaceCar";
import { type CadCar, loadCadCar } from "../cadCar";
import { carMaterial } from "../carLook";
import type { PartKind } from "../partKind";
import { createStage, type Stage } from "../stage";
import { studioEnvironment } from "../studioLight";
import { coastedPosition, type RaceCamera, shotFor } from "./cameras";
import { circuit, LANE } from "./circuit";
import { type Plume, plume } from "./plume";
import { rain } from "./rain";
import { spray } from "./spray";
import { SHARP, streak } from "./streak";

export interface RaceInput {
  trackM: number;
  carUrl: string;
  ghostUrl: string | null;
}

export interface Race {
  backend: Stage["backend"];
  traces: (primary: RaceTrace, ghost: RaceTrace | null) => void;
  camera: (mode: RaceCamera) => void;
  /** Rain is scenery: the race model does not change with it. */
  weather: (wet: boolean) => void;
  seek: (t: number) => void;
  /** Runs the clock at `rate`; `lights` plays the five-light start first. */
  play: (rate: number, lights: boolean) => void;
  pause: () => void;
  snapshot: () => Promise<Blob | null>;
  dispose: () => void;
}

export interface RaceEvents {
  /** Every drawn frame: race time, and how many start lights are lit (0 once racing). */
  frame: (t: number, lights: number) => void;
  end: () => void;
  /** The viewer dragged the picture and now steers the camera. */
  free: () => void;
}

const LIGHT_GAP = 0.42;
const HOLD = 0.75;

interface Runner {
  cad: CadCar;
  trace: RaceTrace | null;
  gas: Plume;
  water: ReturnType<typeof spray>;
  lane: number;
  finish: number | null;
  lineSpeed: number;
}

/** The shared car look, marked so the motion blur leaves the car sharp. */
function paint(kind: PartKind, radius?: number) {
  const material = carMaterial(kind, radius);
  material.outputNode = vec4(output.rgb, SHARP);
  return material;
}

function ghostMaterial() {
  const material = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    // Adds light to the picture, and marks its alpha as a car so the motion blur leaves it sharp.
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneFactor,
    blendSrcAlpha: THREE.ZeroFactor,
    blendDstAlpha: THREE.SrcAlphaFactor,
    opacity: SHARP,
  });
  const facing = normalView.dot(positionView.negate().normalize()).abs();
  const rim = float(1).sub(facing).pow(1.8);
  material.colorNode = vec3(0.35, 0.62, 1).mul(rim.mul(1.1).add(0.07));
  return material;
}

export async function createRace(
  canvas: HTMLCanvasElement,
  input: RaceInput,
  events: RaceEvents,
): Promise<Race> {
  const stage = await createStage(canvas);
  const { renderer, scene, camera, controls } = stage;
  const { trackM } = input;
  scene.background = new THREE.Color(0.0025, 0.004, 0.01);
  scene.fog = new THREE.FogExp2("#121a26", 0.085);
  renderer.toneMappingExposure = 1.05;

  // Rows of floodlights overhead, as the paint sees them.
  scene.environment = studioEnvironment(
    renderer,
    [
      ...[-6, -3, 0, 3, 6].flatMap((x) =>
        [-3.4, 3.4].map((z) => ({
          position: [x, 3.6, z] as [number, number, number],
          size: [1.3, 0.4] as [number, number],
          intensity: 16,
          color: "#eef3ff",
        })),
      ),
      { position: [0, 0.7, 7], size: [16, 0.8], intensity: 0.9, color: "#ffd9ad" },
      { position: [0, 0.6, -7], size: [16, 0.6], intensity: 0.8, color: "#bcd3ff" },
    ],
    0.022,
  );
  scene.environmentIntensity = 0.9;
  scene.add(new THREE.HemisphereLight("#b9cdf0", "#0b0c10", 0.3));
  const key = new THREE.DirectionalLight("#eef3ff", 1.5);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = key.shadow.camera.bottom = -0.36;
  key.shadow.camera.right = key.shadow.camera.top = 0.36;
  key.shadow.camera.near = 0.1;
  key.shadow.camera.far = 3;
  key.shadow.bias = -0.0006;
  key.shadow.normalBias = 0.0014;
  key.shadow.radius = 4;
  scene.add(key, key.target);

  const set = circuit(trackM);
  scene.add(set.group);
  const shower = rain();
  scene.add(shower.object);
  // Wet air glows around every lamp: one soft disc per mast.
  const halo = new THREE.SpriteNodeMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    fog: false,
  });
  const haze = uniform(1);
  const near = smoothstep(0.5, 0, length(uv().sub(0.5)));
  halo.colorNode = vec3(0.62, 0.74, 1).mul(near.pow(3).mul(0.5).add(near.pow(9).mul(1.2)));
  halo.opacityNode = haze.mul(0.42);
  halo.positionNode = (
    uniformArray(set.masts, "vec3").element(instanceIndex) as unknown as THREE.Node<"vec3">
  ).add(vec3(0, 0, 0));
  halo.scaleNode = float(1.5);
  const halos = new THREE.Sprite(halo);
  halos.count = set.masts.length;
  halos.frustumCulled = false;
  halos.renderOrder = 9;
  scene.add(halos);
  // Four lamps leapfrog to the nearest masts; each is out of reach when it moves, so none pops.
  const beams = Array.from({ length: 4 }, () => new THREE.PointLight("#f1f5ff", 5.5, 2.9, 1.6));
  scene.add(...beams);

  const load = async (url: string, lane: number, ghost: boolean): Promise<Runner> => {
    const cad = await loadCadCar(url, ghost ? ghostMaterial : paint);
    const forward = new THREE.Group();
    // The CAD has its nose at low x and z up. The race drives towards +x with y up.
    forward.rotation.set(-Math.PI / 2, 0, Math.PI);
    forward.add(cad.object);
    const holder = new THREE.Group();
    holder.position.z = lane;
    holder.add(forward);
    scene.add(holder);
    if (ghost)
      cad.object.traverse((o) => {
        o.castShadow = false;
      });
    const gas = plume(ghost ? 700 : 1400, lane, { back: cad.length, height: cad.nozzleHeight });
    const water = spray(ghost ? 500 : 1100, lane, {
      front: cad.length * 0.24,
      rear: cad.length * 0.86,
    });
    scene.add(gas.object, water.object);
    return { cad, trace: null, gas, water, lane, finish: null, lineSpeed: 0 };
  };
  const main = await load(input.carUrl, -LANE, false);
  const rival = input.ghostUrl ? await load(input.ghostUrl, LANE, true) : null;

  const pipeline = new THREE.RenderPipeline(renderer);
  const scenePass = pass(scene, camera, { samples: 4 });
  const beauty = scenePass.getTextureNode("output");
  const streaks = streak(beauty, scenePass.getTextureNode("depth"), camera);
  const glow = bloom(beauty, 0.42, 0.7, 1);
  const vignette = smoothstep(1.1, 0.35, length(screenUV.sub(vec2(0.5, 0.52)).mul(vec2(1.05, 1))));
  const lit = streaks.node.add(glow.rgb).mul(mix(float(0.42), float(1), vignette));
  pipeline.outputNode = vec4(saturation(lit.div(0.18).max(0.0001).pow(1.24).mul(0.18), 1.2), 1);

  controls.minDistance = 0.14;
  controls.maxDistance = 7;
  controls.maxPolarAngle = Math.PI / 2 - 0.015;
  controls.enablePan = false;

  let mode: RaceCamera = "auto";
  let t = 0;
  let end = 0;
  let peak = 1;
  let rate = 0; // 0 while paused
  let arming = -1; // seconds into the light sequence, or -1
  let queued = 0;
  let shotId = "";
  let drops = 0;
  let lastX = 0;
  controls.addEventListener("start", () => {
    if (mode === "free") return;
    mode = "free";
    events.free();
  });

  const where = (runner: Runner) => {
    if (!runner.trace) return 0;
    const x = positionAt(t, runner.trace) ?? 0;
    if (runner.finish === null) return Math.min(x, trackM);
    return coastedPosition(x, trackM, t - runner.finish, runner.lineSpeed);
  };

  const pose = (elapsed: number) => {
    const x = where(main);
    const gx = rival?.trace ? where(rival) : x;
    main.cad.object.parent!.parent!.position.x = x;
    main.cad.roll(x);
    main.gas.time.value = main.water.time.value = t;
    if (rival) {
      rival.cad.object.parent!.parent!.position.x = gx;
      rival.cad.object.parent!.parent!.visible = rival.trace !== null;
      rival.gas.object.visible = rival.trace !== null;
      rival.cad.roll(gx);
      rival.gas.time.value = rival.water.time.value = t;
      rival.water.object.visible = rival.trace !== null;
    }
    const middle = x - main.cad.length / 2;
    key.position.set(middle + 0.35, 1.5, 0.75);
    key.target.position.set(middle, 0, 0);
    key.target.updateMatrixWorld();
    const near = set.masts
      .toSorted((a, b) => Math.abs(a.x - middle) - Math.abs(b.x - middle))
      .slice(0, 4);
    near.forEach((mast) => beams[set.masts.indexOf(mast) % 4].position.copy(mast));
    set.uniforms.carX.value = x;
    set.uniforms.clock.value = elapsed;
    set.uniforms.cheer.value = rate > 0 || arming >= 0 ? 1 : 0.25;

    let cut = false;
    if (mode === "free") {
      camera.position.x += x - lastX;
      controls.target.x += x - lastX;
    } else {
      const pace = main.trace ? Math.min(1, Math.max(0, velocityAt(t, main.trace) ?? 0) / peak) : 0;
      const shot = shotFor(mode, { x, rear: Math.min(x, gx), pace, trackM, lane: -LANE });
      cut = shot.id !== shotId;
      shotId = shot.id;
      const shake = rate > 0 ? shot.shake * 0.0016 : 0;
      camera.position.set(
        shot.position[0],
        shot.position[1] + shake * (Math.sin(elapsed * 61) + 0.6 * Math.sin(elapsed * 97 + 1)),
        shot.position[2] + shake * (Math.sin(elapsed * 53 + 2) + 0.6 * Math.sin(elapsed * 83)),
      );
      controls.target.set(...shot.target);
      camera.lookAt(controls.target);
      if (Math.abs(camera.fov - shot.fov) > 0.01) {
        camera.fov = shot.fov;
        camera.updateProjectionMatrix();
      }
    }
    lastX = x;
    // One frame of travel is the shutter; slow motion keeps some streak so it still reads as fast.
    streaks.update(rate > 0 && !cut ? Math.min(1.3, 0.6 / rate) : 0);
  };

  // Build every shader before the first picture, off the main thread, so nothing freezes.
  pose(0);
  await scenePass.compileAsync(renderer);
  stage.start(
    (dt, elapsed) => {
      let lights = 0;
      // Rain slows with the replay, but never freezes while something is moving.
      drops += dt * (rate > 0 ? 0.25 + 0.75 * rate : 0.5);
      shower.time.value = set.uniforms.drops.value = drops;
      if (arming >= 0) {
        arming += dt;
        lights = Math.min(5, 1 + Math.floor(arming / LIGHT_GAP));
        if (arming >= 4 * LIGHT_GAP + HOLD) {
          arming = -1;
          lights = 0;
          rate = queued;
        }
      } else if (rate > 0) t = Math.min(end, t + dt * rate);
      set.lights(lights);
      const live = rate > 0 || arming >= 0;
      pose(elapsed);
      if (live) events.frame(t, lights);
      if (rate > 0 && t >= end) {
        rate = 0;
        events.end();
      }
      return live;
    },
    () => pipeline.render(),
  );

  return {
    backend: stage.backend,
    traces(primary, ghost) {
      end = Math.max(primary.time.at(-1) ?? 0, ghost?.time.at(-1) ?? 0);
      for (const [runner, trace] of [
        [main, primary],
        [rival, ghost],
      ] as const) {
        if (!runner) continue;
        runner.trace = trace;
        runner.finish = trace ? finishTime(trace, trackM) : null;
        runner.lineSpeed =
          trace && runner.finish !== null ? (velocityAt(runner.finish, trace) ?? 0) : 0;
        if (trace) {
          runner.gas.follow(trace);
          runner.water.follow(trace, trackM);
        }
      }
      peak = Math.max(0.01, ...primary.time.map((at) => velocityAt(at, primary) ?? 0));
      stage.redraw();
    },
    camera(next) {
      mode = next;
      stage.redraw();
    },
    weather(wet) {
      const amount = wet ? 1 : 0;
      set.uniforms.wet.value = haze.value = main.water.wet.value = amount;
      if (rival) rival.water.wet.value = amount;
      shower.object.visible = wet;
      (scene.fog as THREE.FogExp2).density = wet ? 0.085 : 0.045;
      stage.redraw();
    },
    seek(at) {
      t = at;
      rate = 0;
      arming = -1;
      stage.redraw();
    },
    play(next, lights) {
      if (t >= end - 1e-6) t = 0;
      if (lights && t === 0) {
        queued = next;
        arming = 0;
      } else rate = next;
      stage.redraw();
    },
    pause() {
      rate = 0;
      arming = -1;
      stage.redraw();
    },
    snapshot: () => {
      pipeline.render();
      return new Promise((resolve) => canvas.toBlob(resolve));
    },
    dispose() {
      set.dispose();
      main.cad.dispose();
      rival?.cad.dispose();
      scene.environment?.dispose();
      pipeline.dispose();
      stage.dispose();
    },
  };
}
