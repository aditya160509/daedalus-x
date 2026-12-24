import * as THREE from "three/webgpu";
import {
  clamp,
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
import { clampedSampleAt } from "@/components/race/raceMath";
import type { RaceTrace } from "@/components/race/useRaceCar";
import { noiseTexture } from "../noise";

const KNOTS = 64;
const LIFE = 0.16; // race seconds a puff of spray hangs in the air

/**
 * Water thrown up behind the wheels. Like the gas plume it is worked out from the race time alone,
 * so it is right at any speed and when scrubbing backwards. Scenery: the race model runs dry.
 */
export function spray(count: number, lane: number, car: { front: number; rear: number }) {
  const time = uniform(0);
  const span = uniform(1);
  const wet = uniform(1);
  const knots = uniformArray(
    Array.from({ length: KNOTS }, () => new THREE.Vector4()),
    "vec4",
  );
  const id = float(instanceIndex).add(0.5).div(count);
  const cycle = floor(time.div(LIFE).sub(id));
  const born = cycle.add(id).mul(LIFE);
  const age = time.sub(born);
  const alive = clamp(age.div(LIFE), 0, 1);
  const k = clamp(born.div(span), 0, 0.9999).mul(KNOTS - 1);
  const a = knots.element(int(floor(k))) as unknown as THREE.Node<"vec4">;
  const b = knots.element(int(floor(k)).add(1)) as unknown as THREE.Node<"vec4">;
  const at = mix(a, b, fract(k)); // x: car position, y: speed over peak speed
  const key = instanceIndex.add(int(cycle).mul(977).toUint());
  const wheel = hash(key.add(3));
  const isRear = wheel.greaterThan(0.36);
  const left = hash(key.add(11)).greaterThan(0.5).select(float(1), float(-1));
  const noise = texture3D(
    noiseTexture(),
    vec3(hash(key), hash(key.add(5)), hash(key.add(9))).add(age.mul(0.6)),
    int(0),
  );
  const lift = hash(key.add(23)).mul(0.75).add(0.25);
  const x = at.x
    .sub(isRear.select(float(car.rear), float(car.front)))
    // Dragged along behind the car at first, then left hanging.
    .add(at.y.mul(age).mul(6.5).mul(alive.oneMinus()))
    .add(noise.x.mul(0.02).mul(alive));
  const y = float(0.004)
    .add(sqrt(alive).mul(lift).mul(0.075).mul(at.y))
    .add(noise.y.mul(0.012).mul(alive))
    .max(0.003);
  const z = float(lane)
    .add(left.mul(0.027))
    .add(noise.z.mul(alive).mul(0.05))
    .add(left.mul(alive).mul(0.012));
  const material = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false });
  material.positionNode = vec3(x, y, z);
  material.scaleNode = mix(float(0.007), float(0.1), sqrt(alive));
  const soft = smoothstep(0.5, 0, length(uv().sub(0.5)));
  // Mist near the lamps is brighter than mist near the road.
  material.colorNode = mix(vec3(0.3, 0.36, 0.44), vec3(0.72, 0.8, 0.92), smoothstep(0, 0.08, y));
  material.opacityNode = soft
    .mul(soft)
    .mul(at.y.mul(at.y))
    .mul(smoothstep(0, 0.08, alive))
    .mul(alive.oneMinus().pow(1.4))
    .mul(born.greaterThan(0).select(float(1), float(0)))
    .mul(wet)
    .mul(0.26);
  const object = new THREE.Sprite(material);
  object.count = count;
  object.frustumCulled = false;
  object.renderOrder = 11;
  return {
    object,
    time,
    wet,
    follow(trace: RaceTrace, trackM: number) {
      const end = Math.max(0.01, trace.time.at(-1) ?? 0.01);
      span.value = end;
      const step = end / (KNOTS - 1);
      const where = (t: number) =>
        Math.min(trackM, clampedSampleAt(t, trace.time, trace.position) ?? 0);
      const speed = Array.from(
        { length: KNOTS },
        (_, i) => (where(i * step + step / 2) - where(Math.max(0, i * step - step / 2))) / step,
      );
      const peak = Math.max(...speed, 1e-6);
      for (let i = 0; i < KNOTS; i++)
        (knots.array[i] as THREE.Vector4).set(where(i * step), speed[i] / peak, 0, 0);
    },
  };
}
