import * as THREE from "three/webgpu";
import {
  clamp,
  exp,
  float,
  Fn,
  getViewPosition,
  If,
  int,
  interleavedGradientNoise,
  Loop,
  max,
  min,
  rtt,
  screenCoordinate,
  screenUV,
  smoothstep,
  texture3D,
  uniform,
  vec3,
  vec4,
} from "three/tsl";
import { lossColor } from "./colors";
import type { FlowField } from "./flowField";

const STEPS = 56;

/** The stage is y up; the solved box is z up. */
const engineering = (v: THREE.Node<"vec3">) => vec3(v.x, v.z.negate(), v.y);

/**
 * The wake as a glowing cloud: how much energy the car took out of the air, integrated along each
 * pixel's line of sight. Energy is total pressure, Cp + (U/U∞)², which is 1 in untouched air.
 * Drawn at half size after the scene, so solid parts hide what is behind them.
 */
export function wakeCloud(
  field: FlowField,
  depth: THREE.TextureNode,
  camera: THREE.PerspectiveCamera,
) {
  const amount = uniform(0);
  const unproject = uniform(camera.projectionMatrixInverse);
  const toWorld = uniform(camera.matrixWorld);
  const origin = vec3(...field.origin);
  const span = vec3(...field.span);

  const march = Fn(() => {
    const light = vec3(0).toVar();
    const clear = float(1).toVar();
    If(amount.greaterThan(0.01), () => {
      const seen = getViewPosition(screenUV, depth.sample(screenUV).r, unproject);
      const reach = seen.length();
      const eye = engineering(toWorld.mul(vec4(0, 0, 0, 1)).xyz).toVar();
      const ray = engineering(toWorld.mul(vec4(seen.div(reach), 0)).xyz).toVar();
      const a = origin.sub(eye).div(ray);
      const b = origin.add(span).sub(eye).div(ray);
      const low = min(a, b);
      const high = max(a, b);
      const start = max(max(low.x, low.y), max(low.z, 0)).toVar();
      const end = min(min(high.x, high.y), min(high.z, reach)).toVar();
      If(end.greaterThan(start), () => {
        const step = end.sub(start).div(STEPS).toVar();
        const at = start.add(step.mul(interleavedGradientNoise(screenCoordinate))).toVar();
        Loop(STEPS, () => {
          const q = eye.add(ray.mul(at)).sub(origin).div(span).toVar();
          const air = texture3D(field.texture, q, int(0)).toVar();
          const total = texture3D(field.pressure, q, int(0)).r.add(air.xyz.dot(air.xyz));
          const loss = clamp(float(0.9).sub(total).div(0.9), 0, 1)
            .mul(air.w)
            // The grid row on the track itself holds the wall value, not the air above it.
            .mul(smoothstep(0.003, 0.009, q.z.mul(span.z)))
            .toVar();
          const thick = float(1).sub(exp(loss.mul(loss).mul(step).mul(amount).mul(-22)));
          light.addAssign(lossColor(loss).mul(thick).mul(clear));
          clear.mulAssign(float(1).sub(thick.mul(0.8)));
          at.addAssign(step);
        });
      });
    });
    return vec4(light, clear);
  });
  const picture = rtt(march(), null, null, { type: THREE.HalfFloatType, resolutionScale: 0.5 });
  return { picture, amount };
}
