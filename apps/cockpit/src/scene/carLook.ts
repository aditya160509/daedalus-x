import * as THREE from "three/webgpu";
import { abs, float, fract, mix, positionLocal, step, texture3D, vec3 } from "three/tsl";
import { noiseTexture } from "./noise";

export type CarGroup = "body" | "front_wing" | "rear_wing" | "wheels" | "cartridge";

/** Team paint. Change it here and every scene follows. */
const TEAM_PAINT = "#0a7f8c";

/** Twill weave from the part's own metre coordinates: 1.2 mm tows, alternating every other tow. */
function carbon() {
  const p = positionLocal.mul(1 / 0.0024);
  const u = p.x.add(p.z);
  const v = p.y.add(p.z.mul(0.5)).add(p.x.mul(0.35));
  const tow = step(0.5, fract(u.add(v.floor().mul(0.5))));
  const thread = abs(fract(v).sub(0.5)).mul(2);
  return mix(float(0.55), float(1), tow).mul(mix(float(0.8), float(1), thread));
}

/** Physically based look for one part group: clear-coated paint, satin carbon, rubber, aluminium. */
export function carMaterial(group: CarGroup): THREE.MeshPhysicalNodeMaterial {
  const material = new THREE.MeshPhysicalNodeMaterial();
  if (group === "wheels") {
    const scuff = texture3D(noiseTexture(), positionLocal.mul(75)).a;
    material.colorNode = mix(vec3(0.012), vec3(0.028), scuff);
    material.roughnessNode = mix(float(0.62), float(0.85), scuff);
    return material;
  }
  if (group === "cartridge") {
    material.color.set("#c7ccd1");
    material.metalness = 1;
    material.roughness = 0.24;
    return material;
  }
  if (group === "front_wing" || group === "rear_wing") {
    const weave = carbon();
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
