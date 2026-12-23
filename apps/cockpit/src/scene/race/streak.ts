import * as THREE from "three/webgpu";
import {
  float,
  Fn,
  getScreenPosition,
  getViewPosition,
  int,
  interleavedGradientNoise,
  length,
  Loop,
  min,
  mix,
  screenCoordinate,
  smoothstep,
  uniform,
  uv,
  vec4,
} from "three/tsl";

/** Alpha written by the cars, so the blur can tell them from the scenery without another buffer. */
export const SHARP = 0.5;
const SAMPLES = 9;

/**
 * Shutter blur for everything that stands still, worked out from depth and the camera's last pose.
 * The cars keep their edges, and smoke and lights cannot corrupt it because they write no depth.
 */
export function streak(
  color: THREE.TextureNode<"vec4">,
  depth: THREE.TextureNode,
  camera: THREE.PerspectiveCamera,
) {
  const shutter = uniform(0);
  const inverse = uniform(new THREE.Matrix4());
  const toPrevious = uniform(new THREE.Matrix4());
  const projection = uniform(new THREE.Matrix4());
  const lastView = new THREE.Matrix4();
  const lastProjection = new THREE.Matrix4();

  const node = Fn(() => {
    const here = uv();
    const view = getViewPosition(here, float(depth.sample(here).r), inverse);
    const before = getScreenPosition(toPrevious.mul(vec4(view, 1)).xyz, projection);
    const path = here.sub(before).mul(shutter).toVar();
    path.mulAssign(min(float(1), float(0.16).div(length(path).max(0.0001))));
    const own = color.sample(here);
    const isCar = smoothstep(0.8, 0.6, own.a).toVar();
    // Noise between samples turns banding into grain, which reads as film.
    const jitter = interleavedGradientNoise(screenCoordinate.xy).sub(0.5);
    const sum = vec4(own.rgb, 1).mul(0.6).toVar();
    Loop({ start: int(0), end: int(SAMPLES), type: "int", condition: "<" }, ({ i }) => {
      const t = float(i).add(0.5).add(jitter).div(SAMPLES).sub(0.5);
      const other = color.sample(here.add(path.mul(t)));
      sum.addAssign(vec4(other.rgb, 1).mul(smoothstep(0.6, 0.8, other.a)));
    });
    return mix(sum.rgb.div(sum.a), own.rgb, isCar);
  });

  return {
    node: node(),
    /** Call once per drawn frame after the camera is placed. */
    update(amount: number) {
      camera.updateMatrixWorld();
      camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
      shutter.value = amount;
      inverse.value.copy(camera.projectionMatrixInverse);
      projection.value.copy(lastProjection);
      toPrevious.value.multiplyMatrices(lastView, camera.matrixWorld);
      lastView.copy(camera.matrixWorldInverse);
      lastProjection.copy(camera.projectionMatrix);
    },
  };
}
