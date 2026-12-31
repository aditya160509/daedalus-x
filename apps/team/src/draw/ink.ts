import * as THREE from "three";

/**
 * A drawing that is solid. Every part has four tones by the way it faces the light, a dark line on each edge, and an
 * outline; what is in front hides what is behind. One thing in each drawing is gold. The rules (one camera, four tones,
 * one lit subject, no words inside) are those of Anatomy by Ryan (MIT, see cinema/licenses/). The code is ours.
 */
export const NIGHT = { tones: ["#0b0d11", "#12161c", "#1b2129", "#2a323c"], line: "#c9bfa9", back: "#000000" };
THREE.ColorManagement.enabled = false; // the tones are chosen as they are seen
const GOLD = new THREE.Color("#e2b262");
const SUN = new THREE.Vector3(-0.42, 0.78, 0.46).normalize();

interface Looks { hot?: number; cut?: { value: number }; side?: number; ghost?: boolean }

const VERTEX = /* glsl */ `
  varying vec3 vN; varying vec3 vP; uniform float grow; uniform vec2 screen;
  void main() {
    vec4 world = modelMatrix * vec4(position, 1.0);
    vN = normalize(mat3(modelMatrix) * normal); vP = position;
    vec4 clip = projectionMatrix * viewMatrix * world;
    if (grow > 0.0) { vec2 way = (projectionMatrix * vec4(mat3(viewMatrix) * vN, 0.0)).xy; clip.xy += normalize(way + 1e-6) * grow * 2.0 / screen * clip.w; }
    gl_Position = clip;
  }`;
const CUT = /* glsl */ `uniform float cut; uniform float side; varying vec3 vN; varying vec3 vP;
  void gone() { if (side != 0.0 && (vP.x - cut) * side > 0.0) discard; }`;

export const screen = { value: new THREE.Vector2(1, 1) };

export class Drawn extends THREE.Group {
  readonly hot = { value: 0 };
  readonly pale = { value: 0 };
  readonly line = { value: 1 };
  readonly face: THREE.Mesh;

  constructor(shape: THREE.BufferGeometry, { hot = 0, cut = { value: 0 }, side = 0, ghost = false }: Looks = {}, sharp = 26) {
    super();
    this.hot.value = hot;
    const same = { cut, side: { value: side }, hot: this.hot, pale: this.pale, gold: { value: GOLD }, screen };
    const tones = NIGHT.tones.map((c) => new THREE.Color(c));
    this.face = new THREE.Mesh(shape, new THREE.ShaderMaterial({
      uniforms: { ...same, tones: { value: tones }, sun: { value: SUN }, grow: { value: 0 } }, vertexShader: VERTEX, side: side ? THREE.DoubleSide : THREE.FrontSide,
      polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 2,
      fragmentShader: /* glsl */ `${CUT} uniform vec3 tones[4]; uniform vec3 sun; uniform vec3 gold; uniform float hot; uniform float pale;
        void main() { gone(); vec3 n = normalize(gl_FrontFacing ? vN : -vN); float k = clamp(dot(n, sun) * 0.5 + 0.5, 0.0, 1.0) * 3.0;
          float i = floor(k); float u = smoothstep(0.32, 0.68, k - i); int a = int(i); int b = min(a + 1, 3);
          vec3 c = mix(tones[a], tones[b], u); vec3 g = gold * mix(0.16, 0.92, pow(k / 3.0, 1.35));
          c = mix(mix(c, g, hot), tones[0], pale * 0.75); gl_FragColor = vec4(c, 1.0); }`,
    }));
    const line = { ...same, line: this.line, ink: { value: new THREE.Color(NIGHT.line) } };
    const ink = /* glsl */ `${CUT} uniform vec3 ink; uniform vec3 gold; uniform float hot; uniform float pale; uniform float line;
      void main() { gone(); gl_FragColor = vec4(mix(ink, gold * 1.15, hot), line * (1.0 - 0.8 * pale)); }`;
    if (!ghost) {
      const rim = new THREE.Mesh(shape, new THREE.ShaderMaterial({ uniforms: { ...line, grow: { value: 1.15 } }, vertexShader: VERTEX, fragmentShader: ink, side: THREE.BackSide, transparent: true }));
      this.add(this.face, rim);
    }
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(shape, sharp), new THREE.ShaderMaterial({ uniforms: { ...line, grow: { value: 0 } }, vertexShader: VERTEX.replace("normalize(mat3(modelMatrix) * normal)", "vec3(0.0)"), fragmentShader: ink, transparent: true }));
    edges.renderOrder = 1;
    this.add(edges);
  }
}

export const box = (w: number, h: number, d: number, x = 0, y = 0, z = 0) => new THREE.BoxGeometry(w, h, d).translate(x, y, z);
export const rod = (r: number, long: number, axis: "x" | "y" | "z" = "y", x = 0, y = 0, z = 0, r2 = r, sides = 28) => {
  const g = new THREE.CylinderGeometry(r2, r, long, sides);
  if (axis === "x") g.rotateZ(-Math.PI / 2);
  if (axis === "z") g.rotateX(Math.PI / 2);
  return g.translate(x, y, z);
};
/** A wheel with teeth, standing in the x-y plane. */
export function cog(r: number, teeth: number, thick: number): THREE.BufferGeometry {
  const s = new THREE.Shape();
  const step = (Math.PI * 2) / teeth;
  for (let i = 0; i < teeth; i++)
    for (const [u, k] of [[0, 0.88], [0.18, 1], [0.5, 1], [0.68, 0.88]]) {
      const a = (i + u) * step;
      const p: [number, number] = [r * k * Math.cos(a), r * k * Math.sin(a)];
      i || u ? s.lineTo(...p) : s.moveTo(...p);
    }
  s.closePath();
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2;
    s.holes.push(new THREE.Path().absarc(0.5 * r * Math.cos(a), 0.5 * r * Math.sin(a), 0.19 * r, 0, Math.PI * 2, true));
  }
  return new THREE.ExtrudeGeometry(s, { depth: thick, bevelEnabled: false, curveSegments: 10 }).translate(0, 0, -thick / 2);
}

export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const soft = (x: number) => { const u = clamp(x); return u * u * (3 - 2 * u); };
