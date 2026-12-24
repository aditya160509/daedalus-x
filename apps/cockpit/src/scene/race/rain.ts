import * as THREE from "three/webgpu";
import {
  cameraPosition,
  cameraProjectionMatrix,
  cameraViewMatrix,
  cross,
  Fn,
  float,
  hash,
  instanceIndex,
  length,
  mod,
  normalize,
  positionGeometry,
  smoothstep,
  uniform,
  varying,
  vec3,
  vec4,
} from "three/tsl";

const BOX = [1.5, 0.8, 1.5] as const;

/**
 * Falling rain: a box of streaks wrapped around the camera, worked out from one clock with nothing
 * stored. After the rain pass of Formula Blood (MIT, credited in THIRD_PARTY.md).
 */
export function rain(count = 2600) {
  const time = uniform(0);
  const strength = uniform(1);
  const material = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  });
  const fade = varying(float(0));
  material.vertexNode = Fn(() => {
    const id = instanceIndex;
    const seed = vec3(hash(id), hash(id.add(7919)), hash(id.add(104729)));
    const box = vec3(...BOX);
    const fall = vec3(0.07, seed.y.mul(-0.25).sub(0.95), 0.03);
    const drop = mod(seed.mul(box).add(fall.mul(time)).sub(cameraPosition), box)
      .sub(box.mul(0.5))
      .add(cameraPosition)
      .toVar();
    const away = drop.sub(cameraPosition);
    const along = normalize(fall);
    const side = normalize(cross(along, normalize(away)));
    const corner = positionGeometry;
    const far = length(away);
    const at = drop
      .add(along.mul(corner.y).mul(seed.z.mul(0.02).add(0.022)))
      .add(side.mul(corner.x).mul(0.00042));
    fade.assign(
      smoothstep(0.16, 0.32, far)
        .mul(smoothstep(0.75, 0.4, far))
        .mul(smoothstep(-0.002, 0.004, drop.y)),
    );
    return cameraProjectionMatrix.mul(cameraViewMatrix.mul(vec4(at, 1)));
  })();
  material.colorNode = vec3(0.62, 0.72, 0.86);
  material.opacityNode = fade.mul(strength).mul(0.2);
  const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), material, count);
  mesh.frustumCulled = false;
  mesh.renderOrder = 14;
  return { object: mesh, time, strength };
}
