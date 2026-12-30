import * as THREE from "three/webgpu";
import * as TSL from "three/tsl";
import { MIDDLE } from "./car";
import type { Node } from "./looks";

const {
  abs, attribute, cameraProjectionMatrix, cross, float, Fn, fract, length, max, mix, modelViewMatrix, normalize, sin,
  smoothstep, step, uniform, varyingProperty, vec3, vec4,
} = TSL as Record<string, Node>;

const POINTS = 64;

/** The feathers of the team's crest, right half: root to tip, with the thickness in the middle (crest units). */
const FEATHERS: { line: [number, number][]; thick: number; share: number }[] = [
  { line: [[398, 372], [424, 334], [458, 296], [496, 252], [571, 181]], thick: 15, share: 20 },
  { line: [[470, 306], [492, 278], [530, 254], [562, 234], [579, 207]], thick: 14, share: 14 },
  { line: [[468, 320], [492, 300], [524, 286], [552, 270], [569, 245]], thick: 13, share: 13 },
  { line: [[468, 333], [490, 317], [514, 309], [540, 300], [557, 279]], thick: 11, share: 11 },
  { line: [[469, 347], [486, 335], [504, 330], [526, 325], [542, 310]], thick: 9, share: 10 },
  { line: [[469, 357], [484, 351], [500, 349], [512, 345], [522, 338]], thick: 7, share: 7 },
];
const SPREAD = 0.0043; // crest units to stage units: wings a good deal wider than the car

/**
 * The solved air around our own car, as thin ribbons that light runs along. At the end the same ribbons
 * let go of the car and lie down as the feathers of the crest.
 */
export class Air {
  readonly object: THREE.Mesh;
  readonly show = uniform(0) as Node;
  readonly clock = uniform(0) as Node;
  /** 0 is air, 1 is wings. */
  readonly wing = uniform(0) as Node;
  /** One beat: 0 is at rest, 1 is all the way down. */
  readonly beat = uniform(0) as Node;
  /** 1 on the black floor, 0 on white. */
  readonly dark = uniform(1) as Node;
  /** A hand in the wind: where it is and how strongly it is felt. */
  readonly hand = uniform(new THREE.Vector3(0, -9, 0)) as Node;
  /** Size of one screen pixel at distance 1, so a line never gets too thin to draw. */
  readonly pixel = uniform(0.001) as Node;

  /** The lines are in random order, so a weak device takes only the first `most`. */
  constructor(file: ArrayBuffer, most: number) {
    const raw = new Int16Array(file);
    const lines = Math.min(most, raw.length / (POINTS * 4));
    const n = lines * POINTS * 2;
    const position = new Float32Array(n * 3);
    const tangent = new Float32Array(n * 3);
    const info = new Float32Array(n * 4); // side, time from the start, speed, offset
    const goal = new Float32Array(n * 4); // place in the wing, and when this line sets off
    const lay = new Float32Array(n * 3);
    const vane = new Float32Array(n * 2); // place on the feather: across, along
    const index: number[] = [];
    const at = (l: number, i: number, c: number) => raw[(l * POINTS + Math.min(POINTS - 1, Math.max(0, i))) * 4 + c] / 4096;

    // Which ribbon becomes which strand of which feather: left lines go left, right lines right.
    const strands: { side: number; curve: THREE.CatmullRomCurve3; off: number; thick: number; feather: number }[] = [];
    const per = lines / 2;
    const total = FEATHERS.reduce((s, f) => s + f.share, 0);
    for (const side of [-1, 1])
      FEATHERS.forEach((f, k) => {
        const count = Math.round((f.share / total) * per);
        const curve = new THREE.CatmullRomCurve3(f.line.map(([x, y]) => new THREE.Vector3(0, (352 - y) * SPREAD, (x - 351) * SPREAD)));
        for (let j = 0; j < count; j++) strands.push({ side, curve, off: count > 1 ? (j / (count - 1)) * 2 - 1 : 0, thick: f.thick * SPREAD, feather: k });
      });
    const order = Array.from({ length: lines }, (_, l) => l).sort((a, b) => at(a, 30, 2) - at(b, 30, 2));
    const up = new THREE.Vector3();
    const p = new THREE.Vector3();
    const d3 = new THREE.Vector3();
    order.forEach((l, rank) => {
      const s = strands[Math.min(strands.length - 1, rank)];
      let clock = 0;
      const offset = (l * 0.618) % 1;
      for (let i = 0; i < POINTS; i++) {
        const d = [0, 1, 2].map((c) => at(l, i + 1, c) - at(l, i - 1, c));
        clock += Math.hypot(...d) / 2 / Math.max(0.2, at(l, i, 3));
        const u = i / (POINTS - 1);
        s.curve.getPoint(u, p);
        s.curve.getTangent(u, d3);
        up.set(0, d3.z, -d3.y); // across the feather
        const fat = Math.sin(Math.PI * Math.min(1, u * 0.93 + 0.07)) ** 0.7 * s.thick * 0.5;
        p.addScaledVector(up, s.off * fat);
        for (const side of [0, 1]) {
          const k = (l * POINTS + i) * 2 + side;
          position.set([at(l, i, 0) - MIDDLE, at(l, i, 1), at(l, i, 2)], k * 3);
          tangent.set(d, k * 3);
          info.set([side * 2 - 1, clock, at(l, i, 3), offset], k * 4);
          goal.set([0.28 + s.feather * 0.03, p.y + 0.5, p.z * s.side, 0.06 * s.feather + 0.14 * (1 - u) + 0.05 * offset], k * 4);
          lay.set([0, d3.y, d3.z * s.side], k * 3);
          vane.set([s.off, u], k * 2);
        }
        if (i < POINTS - 1) {
          const k = (l * POINTS + i) * 2;
          index.push(k, k + 1, k + 2, k + 1, k + 3, k + 2);
        }
      }
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(position, 3));
    g.setAttribute("tangent3", new THREE.BufferAttribute(tangent, 3));
    g.setAttribute("info", new THREE.BufferAttribute(info, 4));
    g.setAttribute("goal", new THREE.BufferAttribute(goal, 4));
    g.setAttribute("vane", new THREE.BufferAttribute(vane, 2));
    g.setAttribute("lay", new THREE.BufferAttribute(lay, 3));
    g.setIndex(index);
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const node: Node = m;
    const data: Node = attribute("info", "vec4");
    const end: Node = attribute("goal", "vec4");
    const t = smoothstep(0, 1, this.wing.mul(1.5).sub(end.w).clamp(0, 1));
    const thin: Node = varyingProperty("float", "thin");
    node.vertexNode = Fn(() => {
      const air: Node = (attribute("position", "vec3") as Node).toVar();
      const away = air.sub(this.hand).toVar();
      away.x.mulAssign(0.45);
      const near = length(away);
      const push = smoothstep(0.42, 0, near).mul(0.2);
      air.addAssign(normalize(vec3(0, away.y, away.z).add(0.0001)).mul(push));
      // On the way they arc up and back, like something taking off.
      // One beat turns each wing about its shoulder, the tips a moment after the rest.
      const side = TSL.sign(end.z) as Node;
      const arm = abs(end.z).sub(0.17);
      const angle = this.beat.mul(arm.mul(0.42).add(0.55)).negate();
      const rise = end.y.sub(0.42);
      const wing = vec3(end.x, arm.mul(sin(angle)).add(rise.mul(TSL.cos(angle) as Node)).add(0.42), arm.mul(TSL.cos(angle) as Node).sub(rise.mul(sin(angle))).add(0.17).mul(side));
      const place = mix(air, wing, t).add(vec3(0.5, 0.32, 0).mul(sin(t.mul(Math.PI)))).toVar();
      const view: Node = modelViewMatrix.mul(vec4(place, 1)).toVar();
      const way = mix(normalize(attribute("tangent3", "vec3") as Node), attribute("lay", "vec3") as Node, t);
      const along = modelViewMatrix.mul(vec4(way, 0)).xyz;
      const across = normalize(cross(along, view.xyz));
      const true_ = mix(float(0.0022), float(0.0036), t);
      const wide = max(true_, view.z.negate().mul(this.pixel).mul(1.05));
      thin.assign(true_.div(wide));
      view.xyz.addAssign(across.mul(data.x).mul(wide));
      return cameraProjectionMatrix.mul(view);
    })();
    const pulse = fract(data.y.mul(0.42).sub(this.clock).add(data.w));
    const head = smoothstep(0.35, 1, pulse);
    const fast = smoothstep(1.0, 1.1, data.z);
    // Light on black: pale gold air, bright where it is fastest. Ink on white.
    const lit = mix(vec3(0.72, 0.62, 0.5), vec3(1.7, 1.02, 0.36), fast);
    const ink = mix(vec3(0.004), vec3(0.62, 0.33, 0.06), fast);
    // Feathers of polished metal: each is a shallow gutter, so a lamp draws one bright line along it.
    const v: Node = attribute("vane", "vec2");
    const line = sin(v.y.mul(2.6).add(this.clock.mul(0.9)).add(end.y.mul(1.6))).mul(0.55).sub(0.1);
    const shine = v.x.sub(line).div(0.3);
    const hot = shine.mul(shine).negate().exp();
    const rim = smoothstep(0.82, 1, abs(v.x));
    const feather = mix(vec3(0.3, 0.135, 0.028), vec3(2.5, 1.62, 0.78), hot).mul(rim.mul(-0.75).add(1)).mul(v.y.mul(0.5).add(0.6));
    node.colorNode = mix(mix(ink, lit, this.dark), feather, t);
    const ends = smoothstep(0, 0.12, data.y).mul(smoothstep(5.2, 4, data.y));
    const strength = mix(head.pow(2.5).mul(0.16).add(0.01), head.pow(2).mul(0.42).add(0.04), fast).mul(ends).mul(mix(float(2.6), float(1), step(0.25, fract(data.w.mul(7.3)))));
    node.opacityNode = smoothstep(1, 0.2, abs(data.x)).mul(mix(strength, float(0.95), t)).mul(thin).mul(this.show);
    m.toneMapped = false;
    this.object = new THREE.Mesh(g, m);
    this.object.frustumCulled = false;
    this.object.renderOrder = 4;
  }
}
