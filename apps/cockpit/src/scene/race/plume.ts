import * as THREE from "three/webgpu";
import {
  clamp,
  exp,
  float,
  floor,
  fract,
  hash,
  instanceIndex,
  int,
  length,
  mix,
  smoothstep,
  sqrt,
  texture3D,
  uniform,
  uniformArray,
  uv,
  vec3,
} from "three/tsl";
import type { RaceTrace } from "@/components/race/useRaceCar";
import { clampedSampleAt } from "@/components/race/raceMath";
import { noiseTexture } from "../noise";

const KNOTS = 48;
const BURN = 0.5;
const LIFE = 0.42;

export interface Plume {
  object: THREE.Object3D;
  time: { value: number };
  follow: (trace: RaceTrace) => void;
}

/**
 * The CO2 cloud, with no simulation state: every puff is worked out from the race time alone, so it
 * is right when scrubbing backwards and costs nothing on the CPU. It thickens with the car's own
 * acceleration. The cloud's shape is illustrative.
 */
export function plume(
  count: number,
  lane: number,
  nozzle: { back: number; height: number },
): Plume {
  const time = uniform(0);
  const knots = uniformArray(
    Array.from({ length: KNOTS }, () => new THREE.Vector4()),
    "vec4",
  );
  const material = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false });
  const id = float(instanceIndex).add(hash(instanceIndex)).div(count);
  const born = id.mul(BURN);
  const age = time.sub(born);
  const alive = clamp(age.div(LIFE), 0, 1);
  const k = clamp(id, 0, 0.9999).mul(KNOTS - 1);
  const a = knots.element(int(floor(k))) as unknown as THREE.Node<"vec4">;
  const b = knots.element(int(floor(k)).add(1)) as unknown as THREE.Node<"vec4">;
  const at = mix(a, b, fract(k)); // x: car position, y: speed, z: push 0..1
  const noise = texture3D(
    noiseTexture(),
    vec3(hash(instanceIndex), hash(instanceIndex.add(5)), hash(instanceIndex.add(9))).add(
      age.mul(0.25),
    ),
    int(0),
  );
  const drift = float(1)
    .sub(exp(age.mul(-13)))
    .div(13);
  // Gas leaves backwards faster than the car goes forwards, then the still air stops it.
  const x = at.x
    .sub(nozzle.back)
    .add(at.y.sub(at.z.mul(17).add(4)).mul(drift))
    .add(noise.x.mul(alive).mul(0.045));
  const wide = sqrt(alive).mul(0.05).add(0.0015);
  const y = float(nozzle.height).add(noise.y.mul(wide)).add(alive.mul(alive).mul(0.035)).max(0.004);
  const z = float(lane).add(noise.z.mul(wide));
  material.positionNode = vec3(x, y, z);
  material.scaleNode = mix(float(0.007), float(0.115), sqrt(alive));
  const soft = smoothstep(0.5, 0, length(uv().sub(0.5)));
  material.colorNode = vec3(0.62, 0.67, 0.74);
  material.opacityNode = soft
    .mul(soft)
    .mul(at.z)
    .mul(smoothstep(0, 0.012, age))
    .mul(alive.oneMinus().pow(1.6))
    .mul(0.3);
  const sprites = new THREE.Sprite(material);
  sprites.count = count;
  sprites.frustumCulled = false;
  sprites.renderOrder = 12;
  return {
    object: sprites,
    time,
    follow(trace) {
      const step = BURN / (KNOTS - 1);
      const where = (t: number) => clampedSampleAt(t, trace.time, trace.position) ?? 0;
      const speeds = Array.from({ length: KNOTS + 1 }, (_, i) => {
        const t = i * step;
        return (where(t + step / 2) - where(Math.max(0, t - step / 2))) / step;
      });
      const pushes = speeds.slice(0, KNOTS).map((v, i) => Math.max(0, speeds[i + 1] - v));
      const most = Math.max(...pushes, 1e-9);
      for (let i = 0; i < KNOTS; i++)
        (knots.array[i] as THREE.Vector4).set(where(i * step), speeds[i], pushes[i] / most, 0);
    },
  };
}
