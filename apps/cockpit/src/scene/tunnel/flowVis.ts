import * as THREE from "three/webgpu";
import {
  abs,
  attribute,
  cameraProjectionMatrix,
  cross,
  Fn,
  modelViewMatrix,
  normalize,
  smoothstep,
  vec3,
  vec4,
} from "three/tsl";
import type { VizMeta } from "@/lib/api/viz";
import { readF32, readU32 } from "@/lib/vizBinary";

/**
 * Flow-vis paint: the fluorescent oil teams brush on before a run. Each streak follows the solved
 * wall shear; oil is swept thin where the air scrubs hard and pools bright where it stalls.
 */
export function flowVisPaint(viz: VizMeta, bin: ArrayBuffer): THREE.Mesh | null {
  const layer = viz.layers.oilflow;
  if (!layer) return null;
  const points = readF32(bin, layer.positions);
  const offsets = readU32(bin, layer.offsets);
  const shear = readF32(bin, layer.scalar);
  const count = points.length / 3;
  const position = new Float32Array(count * 6);
  const tangent = new Float32Array(count * 6);
  const info = new Float32Array(count * 6); // side, shear, how far along the streak
  const index: number[] = [];
  for (let line = 0; line + 1 < offsets.length; line++) {
    const [from, to] = [offsets[line], offsets[line + 1]];
    for (let i = from; i < to; i++) {
      const a = Math.max(from, i - 1);
      const b = Math.min(to - 1, i + 1);
      for (const side of [0, 1]) {
        const k = 2 * i + side;
        for (let c = 0; c < 3; c++) {
          position[3 * k + c] = points[3 * i + c];
          tangent[3 * k + c] = points[3 * b + c] - points[3 * a + c];
        }
        info.set([side * 2 - 1, shear[i], (i - from) / Math.max(1, to - from - 1)], 3 * k);
      }
      if (i + 1 < to) index.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(position, 3));
  geometry.setAttribute("tangent3", new THREE.BufferAttribute(tangent, 3));
  geometry.setAttribute("info", new THREE.BufferAttribute(info, 3));
  geometry.setIndex(index);

  const material = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
  });
  const at = attribute<"vec3">("info", "vec3");
  material.vertexNode = Fn(() => {
    const view = modelViewMatrix.mul(vec4(attribute<"vec3">("position", "vec3"), 1)).toVar();
    const along = modelViewMatrix.mul(vec4(attribute<"vec3">("tangent3", "vec3"), 0)).xyz;
    const across = normalize(cross(along.add(vec3(1e-9, 0, 0)), view.xyz));
    view.xyz.addAssign(across.mul(at.x).mul(0.00026));
    // The streaks sit on the skin; lift them a hair towards the lens so they never sink into it.
    view.xyz.mulAssign(0.9985);
    return cameraProjectionMatrix.mul(view);
  })();
  const scrubbed = smoothstep(0, 2.2, at.y);
  material.colorNode = vec3(0.52, 1, 0.06).mul(scrubbed.oneMinus().mul(0.36).add(0.1));
  material.opacityNode = smoothstep(1, 0.1, abs(at.x))
    .mul(smoothstep(0, 0.12, at.z))
    .mul(smoothstep(1, 0.75, at.z))
    .mul(0.85);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.renderOrder = 5;
  mesh.frustumCulled = false;
  return mesh;
}
