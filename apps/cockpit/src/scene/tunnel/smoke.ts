import * as THREE from "three/webgpu";
import {
  clamp,
  cos,
  float,
  Fn,
  fract,
  hash,
  If,
  instancedArray,
  instanceIndex,
  int,
  length,
  max,
  mix,
  sin,
  smoothstep,
  sqrt,
  texture3D,
  uniform,
  uint,
  uniformArray,
  uv,
  varying,
  vec3,
  vec4,
} from "three/tsl";
import { noiseTexture } from "../noise";
import { speedColor } from "./colors";
import type { FlowField, Point } from "./flowField";

export const MAX_NOZZLES = 64;
const LIFE_M = 1.9; // free-stream metres a puff may travel before it is released again

export interface Smoke {
  object: THREE.Object3D;
  uniforms: {
    amount: { value: number };
    bySpeed: { value: number };
    curl: { value: number };
  };
  setNozzles: (nozzles: readonly Point[]) => void;
  /** Advance the air by `metres` of free-stream travel. */
  advance: (renderer: THREE.WebGPURenderer, metres: number) => void;
}

/**
 * Smoke from a rake of nozzles, carried by the solved velocity field in a compute shader.
 * The paths are the CFD mean flow. The small curl in slow air is a visual stand-in for turbulence
 * the steady solver does not resolve.
 */
export function smokeSystem(field: FlowField, count: number, endX: number): Smoke {
  const state = instancedArray(count, "vec4"); // position, distance travelled (negative: waiting)
  const noise = noiseTexture();
  const travel = uniform(0);
  const clock = uniform(0);
  const nozzleCount = uniform(1);
  const amount = uniform(1);
  const bySpeed = uniform(0);
  const curl = uniform(1);
  const nozzles = uniformArray(
    Array.from({ length: MAX_NOZZLES }, () => new THREE.Vector4(-0.17, 0, 0.03, 0)),
    "vec4",
  );
  const origin = vec3(...field.origin);
  const span = vec3(...field.span);

  const velocity = Fn(([p]: [THREE.Node<"vec3">]) => {
    const q = p.sub(origin).div(span);
    const inside = smoothstep(0, 0.02, q.x)
      .mul(smoothstep(1, 0.9, q.x))
      .mul(smoothstep(0, 0.03, q.y))
      .mul(smoothstep(1, 0.97, q.y))
      .mul(smoothstep(1, 0.96, q.z));
    const v = texture3D(field.texture, clamp(q, 0, 1), int(0));
    return vec4(mix(vec3(1, 0, 0), v.xyz, inside), mix(float(1), v.w, inside));
  });

  const seedAt = Fn(() => {
    const which = float(instanceIndex).mod(nozzleCount).toInt();
    const nozzle = nozzles.element(which) as unknown as THREE.Node<"vec4">;
    const angle = hash(instanceIndex.add(17)).mul(6.2831853);
    const radius = sqrt(hash(instanceIndex.add(91))).mul(0.0008);
    return nozzle.xyz.add(vec3(0, cos(angle).mul(radius), sin(angle).mul(radius)));
  });

  const reset = Fn(() => {
    // Golden-ratio steps space the puffs evenly along a filament. Count along each nozzle's own
    // puffs: counting across all of them can fall into step with the nozzles and leave beads.
    const along = instanceIndex.div(uint(nozzleCount));
    const place = fract(
      float(along.mul(uint(2654435769)))
        .div(4294967296)
        .add(hash(instanceIndex.mod(uint(nozzleCount)))),
    );
    state.element(instanceIndex).assign(vec4(0, 0, -5, place.mul(-LIFE_M)));
  })().compute(count);

  const move = Fn(() => {
    const cell = state.element(instanceIndex);
    const p = cell.xyz.toVar();
    const age = cell.w.toVar();
    const waiting = age.lessThan(0).toVar();
    age.addAssign(travel);
    If(waiting, () => {
      // The part of a step already flown is kept, so a filament is a line and not a row of dots.
      If(age.greaterThanEqual(0), () => {
        p.assign(seedAt().add(vec3(age, 0, 0)));
      });
    }).Else(() => {
      const first = velocity(p);
      const second = velocity(p.add(first.xyz.mul(travel.mul(0.5)))).toVar();
      const slow = clamp(float(1).sub(length(second.xyz)), 0, 1);
      const swirl = texture3D(noise, p.mul(11).sub(vec3(clock.mul(4), 0, 0)), int(0))
        .xyz.mul(0.5)
        .mul(slow.mul(slow).mul(1.25).add(age.mul(0.012)))
        .mul(curl);
      p.addAssign(second.xyz.add(swirl).mul(travel));
      p.z.assign(max(p.z, 0.0006));
      // Gone puffs wait out the rest of one fixed cycle, which keeps every filament evenly filled.
      If(p.x.greaterThan(endX).or(age.greaterThan(LIFE_M)).or(second.w.lessThan(0.3)), () => {
        age.subAssign(LIFE_M);
        If(age.greaterThanEqual(0), () => {
          p.assign(seedAt().add(vec3(age, 0, 0)));
        });
      });
    });
    cell.assign(vec4(p, age));
  })().compute(count);

  const puff = state.toAttribute();
  const material = new THREE.SpriteNodeMaterial({
    transparent: true,
    depthWrite: false,
    // Ordinary blending: looking along a sheet of smoke must give white, not a glare.
  });
  // A puff has one speed, colour and density, so work them out per puff and not per pixel.
  const speed = length(velocity(puff.xyz).xyz).toVar();
  // Slow, mixed air spreads out and thins; fast filaments stay tight and bright.
  const spread = clamp(float(1.02).sub(speed), 0, 1).add(puff.w.mul(0.06));
  material.positionNode = puff.xyz;
  material.scaleNode = mix(float(0.0036), float(0.013), spread);
  const soft = smoothstep(0.5, 0, length(uv().sub(0.5)));
  const lit = mix(vec3(0.72, 0.82, 0.95), vec3(1), smoothstep(0, 0.12, puff.z));
  material.colorNode = varying(mix(lit, speedColor(speed), bySpeed));
  const density = mix(float(0.12), float(0.026), spread)
    // Slow air collects puffs, so thin them by its speed or every eddy burns white.
    .mul(clamp(speed.mul(1.3), 0.12, 1))
    .mul(smoothstep(0, 0.02, puff.w))
    .mul(smoothstep(endX, endX - 0.3, puff.x))
    .mul(amount);
  material.opacityNode = soft.mul(soft).mul(varying(density));
  const sprites = new THREE.Sprite(material);
  sprites.count = count;
  sprites.frustumCulled = false;
  sprites.renderOrder = 10;

  let ready = false;
  let filled = 0;
  return {
    object: sprites,
    uniforms: { amount, bySpeed, curl },
    setNozzles(points) {
      const used = Math.max(1, Math.min(MAX_NOZZLES, points.length));
      for (let i = 0; i < used; i++)
        (nozzles.array[i] as THREE.Vector4).set(...(points[i] ?? points[0]), 0);
      if (nozzleCount.value === used) return;
      nozzleCount.value = used;
      ready = false;
      filled = 0;
    },
    advance(renderer, metres) {
      if (!ready) {
        void renderer.compute(reset);
        ready = true;
      }
      // Fill the tunnel over the first frames instead of making the viewer wait for the smoke.
      const warm = filled < LIFE_M ? 0.16 : 0;
      filled += metres + warm;
      metres += warm;
      // Keep each step below the 4 mm grid so filaments follow the wings instead of skipping them.
      const steps = Math.max(1, Math.ceil(metres / 0.005));
      travel.value = metres / steps;
      for (let i = 0; i < steps; i++) {
        clock.value += travel.value;
        void renderer.compute(move);
      }
    },
  };
}
