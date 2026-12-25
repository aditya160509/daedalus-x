import * as THREE from "three/webgpu";
import {
  abs,
  atan,
  float,
  fract,
  length,
  max,
  mix,
  positionLocal,
  smoothstep,
  step,
  texture3D,
  vec3,
} from "three/tsl";
import { noiseTexture } from "./noise";
import { type PartKind, TEAM_PAINT } from "./partKind";

/** A point on the part in engineering metres (z up), measured from its axle if it is a wheel. */
type PartPosition = THREE.Node<"vec3">;
const HERE: PartPosition = vec3(positionLocal);

/** Twill weave from the part's own metre coordinates: 1.2 mm tows, alternating every other tow. */
function carbon(at: PartPosition) {
  const p = at.mul(1 / 0.0024);
  const u = p.x.add(p.z);
  const v = p.y.add(p.z.mul(0.5)).add(p.x.mul(0.35));
  const tow = step(0.5, fract(u.add(v.floor().mul(0.5))));
  const thread = abs(fract(v).sub(0.5)).mul(2);
  return mix(float(0.55), float(1), tow).mul(mix(float(0.8), float(1), thread));
}

/**
 * Physically based look for one kind of part. `radius` is the wheel's, in metres, and needs a
 * geometry centred on its axle; without it a wheel is plain rubber.
 */
export function carMaterial(
  kind: PartKind,
  radius?: number,
  at: PartPosition = HERE,
): THREE.MeshPhysicalNodeMaterial {
  const material = new THREE.MeshPhysicalNodeMaterial();
  if (kind === "tyre") {
    const scuff = texture3D(noiseTexture(), at.mul(75)).a;
    const rubber = mix(vec3(0.011), vec3(0.024), scuff);
    const rough = mix(float(0.62), float(0.85), scuff);
    material.colorNode = rubber;
    material.roughnessNode = rough;
    if (!radius) return material;
    // Rubber, a thin team band on the sidewall, a machined rim and a carbon cover that shows the roll.
    const disc = at.xz.div(radius);
    const r = length(disc);
    const cover = smoothstep(0.665, 0.655, r);
    const rim = smoothstep(0.645, 0.655, r).mul(smoothstep(0.705, 0.695, r));
    const band = smoothstep(0.815, 0.822, r).mul(smoothstep(0.852, 0.845, r));
    const turn = atan(disc.y, disc.x)
      .div(Math.PI * 2)
      .mul(6);
    const blade = smoothstep(0.1, 0.13, abs(fract(turn.add(r.mul(0.35))).sub(0.5)));
    const spokes = blade.mul(smoothstep(0.2, 0.23, r)).mul(smoothstep(0.62, 0.6, r));
    material.colorNode = mix(
      mix(mix(rubber, vec3(0.9, 0.42, 0.02), band.mul(0.9)), vec3(0.62, 0.65, 0.68), rim),
      mix(vec3(0.05, 0.053, 0.058), vec3(0.008), spokes),
      cover,
    );
    material.metalnessNode = max(rim, cover.mul(0.35));
    material.roughnessNode = mix(mix(rough, float(0.22), rim), float(0.34), cover);
    material.clearcoatNode = cover.mul(0.8);
    return material;
  }
  if (kind === "metal" || kind === "dense") {
    material.color.set(kind === "metal" ? "#c7ccd1" : "#6d7077");
    material.metalness = 1;
    material.roughness = kind === "metal" ? 0.24 : 0.42;
    return material;
  }
  if (kind === "nylon") {
    material.color.set("#17181a");
    material.roughness = 0.78;
    return material;
  }
  if (kind === "helmet") {
    material.color.set("#f0f2f4");
    material.roughness = 0.22;
    material.clearcoat = 1;
    material.clearcoatRoughness = 0.03;
    return material;
  }
  if (kind === "wing" || kind === "halo") {
    const weave = carbon(at);
    material.colorNode = vec3(0.022, 0.023, 0.025).mul(weave);
    material.roughnessNode = mix(float(0.5), float(0.32), weave);
    material.clearcoat = 1;
    material.clearcoatRoughness = 0.12;
    return material;
  }
  const paint = new THREE.Color(TEAM_PAINT);
  material.colorNode = vec3(paint.r, paint.g, paint.b);
  material.metalness = 0.55;
  material.roughness = 0.34;
  material.clearcoat = 1;
  material.clearcoatRoughness = 0.04;
  return material;
}
