import * as THREE from "three/webgpu";
import {
  abs,
  color,
  float,
  Fn,
  fract,
  length,
  max,
  min,
  mix,
  positionWorld,
  reflector,
  smoothstep,
  texture3D,
  uv,
  vec2,
  vec3,
  type uniform,
} from "three/tsl";
import { noiseTexture } from "../noise";

const FLOOR = { x0: -1.05, x1: 1.45, halfWidth: 0.5 };
const HEIGHT = 0.62;

type FloatUniform = ReturnType<typeof uniform<"float", number>>;

export interface TunnelRoom {
  group: THREE.Group;
  /** Turns the fan; `speed` is the display air speed in metres per second. */
  update: (dt: number, speed: number) => void;
  /** The camera that draws the floor reflection seen by `camera`. */
  reflect: (camera: THREE.Camera) => THREE.Camera;
  dispose: () => void;
}

/** The test section: rolling road, acoustic walls, light panels, honeycomb inlet and the drive fan. */
export function tunnelRoom(travel: FloatUniform): TunnelRoom {
  const group = new THREE.Group();
  const length3 = FLOOR.x1 - FLOOR.x0;
  const midX = (FLOOR.x0 + FLOOR.x1) / 2;

  // Floor: polished deck with the moving belt let into the middle, both in one material.
  const mirror = reflector({ resolutionScale: 0.5, generateMipmaps: true });
  mirror.target.rotateX(-Math.PI / 2);
  group.add(mirror.target);
  const deck = new THREE.MeshStandardNodeMaterial({ metalness: 0 });
  const across = abs(positionWorld.z);
  const belt = smoothstep(0.1235, 0.1225, across).mul(
    smoothstep(-0.62, -0.6185, positionWorld.x).mul(smoothstep(1.02, 1.0185, positionWorld.x)),
  );
  const seam = smoothstep(0.1225, 0.1235, across).mul(smoothstep(0.1275, 0.1265, across));
  const run = positionWorld.x.sub(travel);
  const noise = noiseTexture();
  const cloth = texture3D(noise, vec3(run.mul(5), positionWorld.z.mul(75), 0.1)).a;
  const ticks = smoothstep(0.03, 0.02, abs(fract(run.mul(10)).sub(0.5))).mul(
    smoothstep(0.112, 0.113, across).mul(smoothstep(0.119, 0.118, across)),
  );
  const grain = texture3D(noise, vec3(positionWorld.x.mul(1.2), positionWorld.z.mul(20), 0.6))
    .a.mul(2)
    .sub(1);
  deck.colorNode = mix(
    vec3(0.016).add(grain.mul(0.005)),
    vec3(0.006).add(cloth.mul(0.007)).add(ticks.mul(0.12)),
    belt,
  ).add(seam.mul(0.05));
  deck.roughnessNode = mix(float(0.7), float(0.92), belt);
  const fresnel = mix(float(0.28), float(0.08), belt);
  deck.emissiveNode = mirror.blur(mix(float(0.12), float(0.5), belt)).rgb.mul(fresnel);
  deck.envNode = vec3(0); // it has a true mirror; the baked light boxes would only wash it grey
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(length3, FLOOR.halfWidth * 2), deck);
  floor.rotation.x = -Math.PI / 2;
  floor.position.x = midX;
  floor.receiveShadow = true;
  group.add(floor);

  // Side walls: vertical acoustic ribs, single sided, so a camera outside looks straight through.
  const wall = new THREE.MeshStandardNodeMaterial({ metalness: 0.1 });
  const rib = abs(fract(positionWorld.x.mul(38)).sub(0.5)).mul(2);
  const panel = smoothstep(0.985, 0.995, abs(fract(positionWorld.x.mul(2.5)).sub(0.5)).mul(2));
  wall.colorNode = mix(vec3(0.008), vec3(0.05), smoothstep(0.25, 0.75, rib)).mul(panel.oneMinus());
  wall.roughness = 0.75;
  const ribbon = smoothstep(0.004, 0.0025, abs(positionWorld.y.sub(0.445)));
  wall.emissiveNode = color("#dfe9ff").mul(ribbon.mul(3.2));
  for (const side of [-1, 1]) {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(length3, HEIGHT), wall);
    mesh.position.set(midX, HEIGHT / 2, side * FLOOR.halfWidth);
    mesh.rotation.y = side < 0 ? 0 : Math.PI;
    mesh.receiveShadow = true;
    group.add(mesh);
  }

  // Ceiling: dark, with long light panels over the car.
  const ceiling = new THREE.MeshStandardNodeMaterial({ color: "#0b0b0c", roughness: 0.9 });
  const along = abs(fract(positionWorld.x.mul(2.2)).sub(0.5));
  const lamp = smoothstep(0.43, 0.42, along).mul(
    smoothstep(0.035, 0.034, abs(abs(positionWorld.z).sub(0.15))),
  );
  ceiling.emissiveNode = color("#f3f6ff").mul(lamp.mul(5));
  const roof = new THREE.Mesh(new THREE.PlaneGeometry(length3, FLOOR.halfWidth * 2), ceiling);
  roof.rotation.x = Math.PI / 2;
  roof.position.set(midX, HEIGHT, 0);
  group.add(roof);

  // Upstream: the honeycomb that straightens the air, glowing faintly from behind.
  const comb = new THREE.MeshBasicNodeMaterial();
  const cell = Fn(() => {
    const p = uv()
      .mul(vec2(FLOOR.halfWidth * 2, HEIGHT))
      .mul(52);
    const s = vec2(1, 1.7320508);
    const a = p.sub(s.mul(0.5)).div(s);
    const b = p.div(s);
    const ga = fract(b).sub(0.5).mul(s);
    const gb = fract(a).sub(0.5).mul(s);
    const da = max(abs(ga.x).mul(0.5).add(abs(ga.y).mul(0.8660254)), abs(ga.x));
    const db = max(abs(gb.x).mul(0.5).add(abs(gb.y).mul(0.8660254)), abs(gb.x));
    return min(da, db);
  })();
  const open = smoothstep(0.45, 0.4, cell);
  const glow = smoothstep(0.62, 0.05, length(uv().sub(vec2(0.5, 0.45))));
  comb.colorNode = mix(vec3(0.006), vec3(0.075, 0.1, 0.13).mul(glow.mul(1.3).add(0.05)), open);
  const inlet = new THREE.Mesh(new THREE.PlaneGeometry(FLOOR.halfWidth * 2, HEIGHT), comb);
  inlet.rotation.y = Math.PI / 2;
  inlet.position.set(FLOOR.x0, HEIGHT / 2, 0);
  group.add(inlet);

  // Downstream: a round throat in the end wall with the drive fan turning behind it.
  const throat = new THREE.Vector3(FLOOR.x1, 0.31, 0);
  const shape = new THREE.Shape([
    new THREE.Vector2(-FLOOR.halfWidth, -throat.y),
    new THREE.Vector2(FLOOR.halfWidth, -throat.y),
    new THREE.Vector2(FLOOR.halfWidth, HEIGHT - throat.y),
    new THREE.Vector2(-FLOOR.halfWidth, HEIGHT - throat.y),
  ]);
  shape.holes.push(new THREE.Path().absarc(0, 0, 0.27, 0, Math.PI * 2, true));
  const endWall = new THREE.Mesh(
    new THREE.ShapeGeometry(shape, 72),
    new THREE.MeshStandardNodeMaterial({
      color: "#26282b",
      roughness: 0.6,
      side: THREE.DoubleSide,
    }),
  );
  endWall.rotation.y = -Math.PI / 2;
  endWall.position.copy(throat);
  group.add(endWall);
  const lip = new THREE.Mesh(
    new THREE.TorusGeometry(0.272, 0.008, 16, 96),
    new THREE.MeshStandardNodeMaterial({ color: "#aeb4ba", metalness: 1, roughness: 0.3 }),
  );
  lip.rotation.y = Math.PI / 2;
  lip.position.copy(throat);
  group.add(lip);
  const duct = new THREE.Mesh(
    new THREE.CylinderGeometry(0.27, 0.27, 0.5, 72, 1, true),
    new THREE.MeshStandardNodeMaterial({
      color: "#131416",
      roughness: 0.55,
      metalness: 0.4,
      side: THREE.BackSide,
    }),
  );
  duct.rotation.z = Math.PI / 2;
  duct.position.set(throat.x + 0.25, throat.y, 0);
  group.add(duct);
  const back = new THREE.Mesh(
    new THREE.CircleGeometry(0.27, 64),
    new THREE.MeshBasicNodeMaterial({ color: "#0c1218" }),
  );
  back.rotation.y = -Math.PI / 2;
  back.position.set(throat.x + 0.5, throat.y, 0);
  group.add(back);

  const fan = new THREE.Group();
  fan.position.set(throat.x + 0.16, throat.y, 0);
  const bladeShape = new THREE.PlaneGeometry(0.075, 0.2, 6, 18);
  const at = bladeShape.getAttribute("position");
  for (let i = 0; i < at.count; i++) {
    // Real fan blades twist: steep at the hub, flat at the tip, wider in the middle.
    const r = (at.getY(i) + 0.1) / 0.2;
    const chord = at.getX(i) * (0.72 + 0.5 * Math.sin(Math.PI * Math.min(1, r * 0.8 + 0.15)));
    const twist = 1.05 - 0.62 * r;
    at.setXYZ(i, chord * Math.cos(twist), 0.062 + r * 0.2, chord * Math.sin(twist) + 0.012 * r * r);
  }
  bladeShape.computeVertexNormals();
  const blades = new THREE.InstancedMesh(
    bladeShape,
    new THREE.MeshPhysicalNodeMaterial({
      color: "#1c1e21",
      roughness: 0.32,
      metalness: 0.3,
      clearcoat: 1,
      clearcoatRoughness: 0.2,
      side: THREE.DoubleSide,
    }),
    11,
  );
  const spin = new THREE.Matrix4();
  for (let i = 0; i < 11; i++) blades.setMatrixAt(i, spin.makeRotationZ((i / 11) * Math.PI * 2));
  const rotor = new THREE.Group();
  rotor.add(blades);
  const nose = new THREE.Mesh(
    new THREE.SphereGeometry(0.066, 40, 24, 0, Math.PI * 2, 0, Math.PI / 2),
    new THREE.MeshPhysicalNodeMaterial({ color: "#d5dade", metalness: 0.9, roughness: 0.22 }),
  );
  nose.rotation.x = -Math.PI / 2;
  nose.scale.set(1, 1.5, 1);
  rotor.add(nose);
  rotor.rotation.y = Math.PI / 2;
  fan.add(rotor);
  group.add(fan);

  return {
    group,
    update(dt, speed) {
      rotor.rotateZ(-dt * Math.min(9, speed * 14));
    },
    reflect: (camera) => mirror.reflector.getVirtualCamera(camera),
    dispose() {
      mirror.dispose();
    },
  };
}
