import * as THREE from "three/webgpu";
import {
  abs,
  clamp,
  float,
  fract,
  fwidth,
  int,
  length,
  max,
  mix,
  positionLocal,
  smoothstep,
  texture3D,
  uniform,
  vec2,
  vec3,
} from "three/tsl";
import { lossColor, signedColor, speedColor } from "./colors";
import type { FlowField, Point } from "./flowField";

export type PlaneAxis = "x" | "y" | "z";
/** Energy left in the air, air speed, static pressure, or air moving sideways. */
export type PlaneField = "energy" | "speed" | "pressure" | "swirl";
export const PLANE_FIELDS: readonly PlaneField[] = ["energy", "speed", "pressure", "swirl"];

/** Difference shown at full colour, per field. */
const DELTA_RANGE = 0.25;

/** One movable slice through the solved air. `laser` glows in a dark tunnel; otherwise it is a chart. */
export function scanPlane(field: FlowField) {
  const which = uniform(0);
  const laser = uniform(1);
  const compare = uniform(0);
  const other = {
    air: texture3D(field.texture, vec3(0), int(0)),
    cp: texture3D(field.pressure, vec3(0), int(0)),
    origin: uniform(new THREE.Vector3(...field.origin)),
    span: uniform(new THREE.Vector3(...field.span)),
  };
  const p = positionLocal;
  const read = (
    air: ReturnType<typeof texture3D>,
    cp: ReturnType<typeof texture3D>,
    q: THREE.Node<"vec3">,
  ) => {
    const inside = clamp(q, 0, 1);
    const a = air.sample(inside).toVar();
    const pressure = cp.sample(inside).r.toVar();
    const speed = length(a.xyz);
    const value = which
      .lessThan(0.5)
      .select(
        pressure.add(speed.mul(speed)),
        which
          .lessThan(1.5)
          .select(speed, which.lessThan(2.5).select(pressure, length(vec2(a.y, a.z)))),
      );
    return { value, valid: a.w };
  };
  const q = p.sub(vec3(...field.origin)).div(vec3(...field.span));
  const here = read(
    texture3D(field.texture, vec3(0), int(0)),
    texture3D(field.pressure, vec3(0), int(0)),
    q,
  );
  const there = read(other.air, other.cp, p.sub(other.origin).div(other.span));
  const value = here.value.toVar();
  const delta = there.value.sub(value);

  const plain = which
    .lessThan(0.5)
    .select(
      lossColor(float(1).sub(value)),
      which
        .lessThan(1.5)
        .select(
          speedColor(value),
          which
            .lessThan(2.5)
            .select(signedColor(value.mul(0.5).add(0.5)), lossColor(value.mul(2.5))),
        ),
    );
  const difference = signedColor(delta.div(DELTA_RANGE * 2).add(0.5));
  // How far the air is from untouched: 1 for energy and speed, 0 for the others.
  const disturbed = abs(value.sub(which.lessThan(1.5).select(float(1), float(0))));
  const interest = smoothstep(0.015, 0.22, mix(disturbed, abs(delta), compare));
  const steps = value.mul(10);
  const line = smoothstep(
    1.4,
    0.4,
    abs(fract(steps.sub(0.5)).sub(0.5)).div(fwidth(steps).max(1e-4)),
  );
  const chart = mix(plain, difference, compare).mul(mix(float(1), float(0.72), line));
  const edge = max(max(abs(q.x.sub(0.5)), abs(q.y.sub(0.5))), abs(q.z.sub(0.5)));

  const material = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    // The colour below is already multiplied by its cover, so a laser can add light without any.
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneMinusSrcAlphaFactor,
  });
  // The grid row on the track itself holds the wall value, not the air above it.
  const solid = here.valid
    .mul(mix(float(1), there.valid, compare))
    .mul(smoothstep(0.0045, 0.008, p.z));
  const glow = interest.mul(1.1).add(0.015);
  const strength = mix(smoothstep(0, 0.3, interest).mul(0.82).add(0.1), glow, laser).mul(solid);
  material.colorNode = mix(chart, mix(plain, difference, compare), laser)
    .mul(strength)
    .mul(smoothstep(0.5, 0.49, edge));
  material.opacityNode = strength.mul(float(1).sub(laser)).mul(smoothstep(0.5, 0.49, edge));

  const mesh = new THREE.Mesh(new THREE.BufferGeometry(), material);
  mesh.renderOrder = 7;
  mesh.frustumCulled = false;
  const corners = new THREE.BufferAttribute(new Float32Array(12), 3);
  mesh.geometry.setAttribute("position", corners);
  mesh.geometry.setIndex([0, 1, 2, 2, 1, 3]);

  return {
    mesh,
    which,
    laser,
    /** Puts the slice at `at` metres along `axis`. */
    place(axis: PlaneAxis, at: number) {
      const n = { x: 0, y: 1, z: 2 }[axis];
      const [a, b] = [0, 1, 2].filter((k) => k !== n);
      for (let i = 0; i < 4; i++) {
        const point: Point = [0, 0, 0];
        point[n] = Math.min(field.origin[n] + field.span[n], Math.max(field.origin[n], at));
        point[a] = field.origin[a] + (i & 1 ? field.span[a] : 0);
        point[b] = field.origin[b] + (i & 2 ? field.span[b] : 0);
        corners.setXYZ(i, ...point);
      }
      corners.needsUpdate = true;
      mesh.geometry.computeBoundingSphere();
    },
    /** Shows `against` minus this run, or this run alone. */
    against(next: FlowField | null) {
      compare.value = next ? 1 : 0;
      const shown = next ?? field;
      other.air.value = shown.texture;
      other.cp.value = shown.pressure;
      other.origin.value.set(...shown.origin);
      other.span.value.set(...shown.span);
    },
  };
}
