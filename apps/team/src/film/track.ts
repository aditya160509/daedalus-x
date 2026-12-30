import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { MIDDLE } from "./car";
import type { Node } from "./looks";

const { abs, float, floor, fract, max, mix, mod, mx_noise_float, positionWorld, smoothstep, step, uniform, uv, vec3 } =
  TSL as Record<string, Node>;

/** Twenty metres, at the car's scale: ten units to the metre. */
export const LENGTH = 200;

/** The studio floor becomes the track: white lines slide past, the car stays under the camera. */
export class Track {
  readonly object = new THREE.Group();
  readonly travelled = uniform(0) as Node;
  readonly speed = uniform(0) as Node;
  readonly show = uniform(0) as Node;
  /** How far the world moves while the shutter is open, in stage units. */
  readonly blur = uniform(0) as Node;
  private gate: THREE.Mesh;

  constructor() {
    const lane = new THREE.Mesh(new THREE.PlaneGeometry(90, 14), new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false }));
    const n: Node = lane.material;
    const x = positionWorld.x.sub(this.travelled);
    const z = positionWorld.z;
    const edge = smoothstep(0.026, 0.02, abs(abs(z).sub(1.12)));
    // One mark for every metre, drawn out by the shutter; the same paint over a longer way is fainter.
    const near = abs(fract(x.div(10)).sub(0.5)).mul(10);
    const half = this.blur.mul(0.5).add(0.03);
    const mark = smoothstep(half.add(0.01), half.sub(0.01).mul(0.6), near).mul(step(abs(z), 1.12)).mul(float(0.06).div(half.mul(2)).pow(1.25));
    // The floor itself: worn paint and dust, drawn into long threads by the shutter.
    const long = this.blur.mul(1.6).add(0.5);
    const wear = (at: number, wide: number): Node => mx_noise_float(vec3(x.div(long.mul(at)), z.mul(wide), at)).mul(0.5).add(0.5);
    const dust = smoothstep(0.56, 0.86, wear(1, 21).mul(0.6).add(wear(2.3, 47).mul(0.4))).mul(0.05).mul(smoothstep(3, 1.2, abs(z)));
    n.colorNode = vec3(1.5, 1.42, 1.3);
    n.opacityNode = max(edge.mul(0.85), mark, dust).mul(this.show).mul(smoothstep(26, 5, abs(positionWorld.x)));
    lane.rotation.x = -Math.PI / 2;
    lane.position.y = 0.0008;
    lane.renderOrder = 1;

    // The finish is painted on the floor, so nothing ever stands in front of the clock.
    this.gate = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 2.24), new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false }));
    const c = floor(uv().x.mul(3)).add(floor(uv().y.mul(8)));
    (this.gate.material as Node).colorNode = mix(vec3(0.004), vec3(1), mod(c, 2));
    (this.gate.material as Node).opacityNode = this.show;
    this.gate.rotation.x = -Math.PI / 2;
    this.gate.position.y = 0.0009;
    this.gate.renderOrder = 2;
    this.object.add(lane, this.gate);
  }

  set(distance: number, speed: number, show: number, blur: number): void {
    this.blur.value = blur;
    this.object.visible = show > 0.001;
    this.travelled.value = distance;
    this.speed.value = speed;
    this.show.value = show;
    this.gate.position.x = -LENGTH + distance - MIDDLE;
    this.gate.visible = this.gate.position.x > -44;
  }
}
