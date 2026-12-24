import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import * as THREE from "three/webgpu";
import {
  abs,
  attribute,
  cameraPosition,
  clamp,
  color,
  float,
  floor,
  fract,
  fwidth,
  hash,
  instanceIndex,
  length,
  max,
  mix,
  normalize,
  normalWorld,
  positionLocal,
  positionWorld,
  reflector,
  sin,
  smoothstep,
  step,
  texture,
  texture3D,
  uniform,
  uv,
  vec2,
  vec3,
} from "three/tsl";
import { noiseTexture } from "../noise";

/** The set is a Grand Prix straight at the car's own scale: a 5.6 m Formula 1 car is 0.215 m here. */
const SCALE = 0.215 / 5.6;
export const LANE = 0.09;
const ROAD = 0.23; // half width, close to the real board
const KERB = 0.034;
const WALL = 0.68;
const BEFORE = 3;
const AFTER = 5;

export interface Circuit {
  group: THREE.Group;
  uniforms: {
    clock: { value: number };
    cheer: { value: number };
    carX: { value: number };
    /** 0 dry to 1 soaked. */
    wet: { value: number };
    /** Clock of the falling rain, which slows with the replay. */
    drops: { value: number };
  };
  /** Start lights lit, 0 to 5; `go` shows the all-out state. */
  lights: (lit: number) => void;
  masts: THREE.Vector3[];
  dispose: () => void;
}

function lettering(
  text: string,
  { w, h, ink, ground, size }: { w: number; h: number; ink: string; ground: string; size: number },
) {
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const pen = canvas.getContext("2d")!;
  pen.fillStyle = ground;
  pen.fillRect(0, 0, w, h);
  pen.fillStyle = ink;
  const family = getComputedStyle(document.body).getPropertyValue("--font-archivo") || "sans-serif";
  pen.font = `800 ${size}px ${family}`;
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.fillText(text, w / 2, h / 2 + size * 0.04);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 8;
  map.wrapS = THREE.RepeatWrapping;
  return map;
}

function boxes(
  list: { at: [number, number, number]; size: [number, number, number] }[],
  material: THREE.Material,
) {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), material, list.length);
  const m = new THREE.Matrix4();
  list.forEach(({ at, size }, i) => mesh.setMatrixAt(i, m.makeScale(...size).setPosition(...at)));
  mesh.frustumCulled = false;
  return mesh;
}

export function circuit(trackM: number): Circuit {
  const group = new THREE.Group();
  const clock = uniform(0);
  const cheer = uniform(0.25);
  const carX = uniform(0);
  const wet = uniform(1);
  const drops = uniform(0);
  const noise = noiseTexture();
  const from = -BEFORE;
  const long = trackM + BEFORE + AFTER;
  const mid = from + long / 2;
  const x = positionWorld.x;
  const z = positionWorld.z;
  const side = abs(z);

  // Ground: road, kerbs, painted run-off and grass-free paddock tarmac in one draw call.
  const mirror = reflector({ resolutionScale: 0.6, generateMipmaps: true });
  mirror.target.rotateX(-Math.PI / 2);
  group.add(mirror.target);
  const ground = new THREE.MeshLambertNodeMaterial(); // its shine is the mirror below
  const grit = texture3D(noise, vec3(x.mul(31), z.mul(31), 0.3)).a;
  const fine = texture3D(noise, vec3(x.mul(9), z.mul(9), 0.7)).a;
  const patch = texture3D(noise, vec3(x.mul(0.35), z.mul(1.6), 0.5)).a;
  const inRoad = smoothstep(ROAD + 0.0008, ROAD - 0.0008, side);
  const rubber = max(
    smoothstep(0.05, 0.012, abs(abs(z).sub(LANE + 0.026))),
    smoothstep(0.05, 0.012, abs(abs(z).sub(LANE - 0.026))),
  ).mul(smoothstep(-0.4, 0.6, x));
  const asphalt = vec3(0.017, 0.0175, 0.019)
    .mul(grit.mul(1.1).add(0.45))
    .mul(patch.mul(0.5).add(0.75))
    .mul(rubber.mul(0.45).oneMinus());
  const line = (at: number, half: number) =>
    smoothstep(half + 0.0009, half - 0.0004, abs(side.sub(at)));
  const across = (at: number, half: number) =>
    smoothstep(half + 0.0009, half - 0.0004, abs(x.sub(at)));
  const worn = smoothstep(0.12, 0.45, fine).mul(0.35).add(0.5);
  // Lane tethers' guide lines, the edge lines, the start line and one mark every metre.
  const metre = smoothstep(0.03, 0.025, abs(fract(x.add(0.5)).sub(0.5))).mul(
    smoothstep(0.012, 0.011, abs(side.sub(ROAD - 0.026))),
  );
  const box = line(LANE, 0.062)
    .sub(line(LANE, 0.058))
    .mul(smoothstep(-0.27, -0.268, x))
    .mul(smoothstep(0.002, 0, x))
    .add(across(0.004, 0.0045).mul(line(LANE, 0.062)));
  const paint = clamp(
    line(ROAD - 0.008, 0.0035)
      .add(line(LANE, 0.0007))
      .add(metre.mul(0.6))
      .add(box),
    0,
    1,
  ).mul(worn);
  const checker = fract(
    floor(x.mul(1 / 0.023))
      .add(floor(z.mul(1 / 0.023)))
      .mul(0.5),
  ).mul(2);
  const onLine = across(trackM + 0.023, 0.046);
  let road = mix(asphalt, vec3(0.62), paint);
  road = mix(road, mix(vec3(0.012), vec3(0.7), checker), onLine.mul(0.92));

  const inKerb = smoothstep(ROAD + KERB, ROAD + KERB - 0.001, side).mul(inRoad.oneMinus());
  const stripe = step(0.5, fract(x.mul(1 / 0.12)));
  const kerb = mix(vec3(0.42, 0.012, 0.016), vec3(0.62), stripe).mul(fine.mul(0.5).add(0.6));
  const chevron = smoothstep(0.9, 0.905, fract(x.add(side.mul(0.9)).mul(2.6)));
  const runoff = mix(vec3(0.011, 0.012, 0.014), vec3(0.008, 0.07, 0.085), chevron).mul(
    grit.mul(0.35).add(0.8),
  );
  const outer = mix(runoff, vec3(0.014, 0.015, 0.017), smoothstep(WALL - 0.02, WALL, side));
  // Standing water collects in hollows and along the edges; tyres push it off their own line.
  // Shape and drying line after the road shader of Formula Blood (MIT).
  const low = texture3D(noise, vec3(x.mul(0.62), z.mul(1.3), 0.21))
    .a.mul(0.7)
    .add(texture3D(noise, vec3(x.mul(2.7), z.mul(3.1), 0.83)).a.mul(0.3))
    .add(smoothstep(ROAD * 0.5, ROAD, side).mul(0.12))
    .sub(rubber.mul(0.1));
  const film = smoothstep(0.44, 0.58, low).mul(wet).mul(inKerb.mul(0.75).oneMinus());
  ground.colorNode = mix(mix(outer, kerb, inKerb), road, inRoad).mul(
    mix(float(1), mix(float(0.6), float(0.34), film), wet),
  );
  // Rings where drops land: each cell of a grid fires one at its own moment.
  const rings = (size: number, seed: number) => {
    const p = vec2(x, z).div(size);
    const cell = floor(p);
    const key = cell.x.mul(127.1).add(cell.y.mul(311.7)).add(seed);
    const phase = fract(drops.mul(1.6).add(fract(sin(key).mul(43758.5453))));
    const from = fract(p).sub(0.5);
    const d = length(from);
    const ring = smoothstep(0.09, 0, abs(d.sub(phase.mul(0.42)))).mul(phase.oneMinus().pow(2));
    return from.div(d.max(0.001)).mul(ring);
  };
  const ripple = rings(0.034, 1).add(rings(0.021, 57)).mul(film);
  const chop = texture3D(noise, vec3(x.mul(6), z.mul(6), drops.mul(0.05))).xy.mul(0.0022);
  mirror.uvNode = mirror.uvNode!.add(ripple.mul(0.012).add(chop.mul(film.mul(0.6).add(0.4))));
  // Water mirrors hardest at a glancing angle; wet stone between the puddles only smears the lights.
  const grazing = float(1).sub(clamp(normalize(cameraPosition.sub(positionWorld)).y, 0, 1));
  const fresnel = grazing.pow(4).mul(0.85).add(0.1);
  const damp = mix(float(0.05), float(0.17), patch).mul(grit.mul(0.8).add(0.3));
  const soaked = mix(grit.mul(0.35).add(0.35), float(1), film).mul(fresnel);
  const reflected = mirror.blur(mix(float(0.42), mix(float(0.3), float(0.015), film), wet)).rgb;
  ground.emissiveNode = reflected.mul(mix(damp, soaked, wet));
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(long + 8, 14), ground);
  plane.rotation.x = -Math.PI / 2;
  plane.position.x = mid;
  plane.receiveShadow = true;
  group.add(plane);

  // Raised kerb lips catch the light at grazing angles.
  const lip = new THREE.MeshStandardNodeMaterial({ roughness: 0.55 });
  lip.colorNode = mix(vec3(0.42, 0.012, 0.016), vec3(0.62), stripe);
  group.add(
    boxes(
      [-1, 1].map((s) => ({
        at: [mid, 0.0012, s * (ROAD + KERB * 0.62)] as [number, number, number],
        size: [long, 0.0034, KERB * 0.6] as [number, number, number],
      })),
      lip,
    ),
  );

  // Barriers with the team name, 1.1 m high at full scale.
  const wallH = 1.15 * SCALE;
  const board = lettering("VELOIRA", {
    w: 1024,
    h: 128,
    ink: "#f4f6f8",
    ground: "#087684",
    size: 96,
  });
  const dark = lettering("DAEDALUS X", {
    w: 1024,
    h: 128,
    ink: "#d9dee3",
    ground: "#101215",
    size: 88,
  });
  const wall = new THREE.MeshStandardNodeMaterial({ roughness: 0.5 });
  const cell = x.mul(1 / (wallH * 8));
  const at = vec2(fract(cell), positionWorld.y.div(wallH));
  // Mirror the letters on the far wall so both sides read left to right from the track.
  const flip = vec2(mix(at.x, at.x.oneMinus(), step(0, z)), at.y);
  wall.colorNode = mix(
    texture(board, flip).rgb,
    texture(dark, flip).rgb,
    step(0.5, fract(floor(cell).mul(0.5))),
  ).mul(0.8);
  group.add(
    boxes(
      [-1, 1].map((s) => ({
        at: [mid, wallH / 2, s * WALL] as [number, number, number],
        size: [long, wallH, 0.012] as [number, number, number],
      })),
      wall,
    ),
  );

  // Catch fence: real wire spacing, faded to its average cover before it can shimmer.
  const fenceH = 3.4 * SCALE;
  const wire = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const pitch = 0.011;
  const lineAlpha = (p: THREE.Node<"float">) => {
    const w = fwidth(p);
    const d = abs(fract(p).sub(0.5));
    return smoothstep(w.add(0.05), 0.05, d)
      .mul(smoothstep(0.9, 0.25, w))
      .add(smoothstep(0.25, 0.9, w).mul(0.1));
  };
  wire.colorNode = vec3(0.22, 0.25, 0.28);
  wire.opacityNode = max(lineAlpha(x.div(pitch)), lineAlpha(positionWorld.y.div(pitch))).mul(0.42);
  for (const s of [-1, 1]) {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(long, fenceH), wire);
    mesh.position.set(mid, wallH + fenceH / 2, s * (WALL + 0.004));
    group.add(mesh);
  }
  const steel = new THREE.MeshStandardNodeMaterial({
    color: "#5b636b",
    metalness: 0.8,
    roughness: 0.4,
  });
  const posts: { at: [number, number, number]; size: [number, number, number] }[] = [];
  for (let px = from; px < from + long; px += 0.16)
    for (const s of [-1, 1])
      posts.push({
        at: [px, (wallH + fenceH) / 2, s * (WALL + 0.007)],
        size: [0.004, wallH + fenceH, 0.004],
      });
  group.add(boxes(posts, steel));

  // Floodlight masts, alternating sides. They are also the moving highlights on the paint.
  const masts: THREE.Vector3[] = [];
  const mastParts: typeof posts = [];
  const lamps: typeof posts = [];
  const mastH = 1.02;
  for (let i = 0; from + 1 + i * 1.6 < from + long - 1; i++) {
    const px = from + 1 + i * 1.6;
    const s = i % 2 ? 1 : -1;
    masts.push(new THREE.Vector3(px, mastH, s * 0.86));
    mastParts.push({ at: [px, mastH / 2, s * 0.92], size: [0.014, mastH, 0.014] });
    mastParts.push({ at: [px, mastH, s * 0.89], size: [0.2, 0.09, 0.012] });
    for (let row = 0; row < 2; row++)
      for (let c = 0; c < 5; c++)
        lamps.push({
          at: [px + (c - 2) * 0.037, mastH + (row - 0.5) * 0.04, s * 0.88],
          size: [0.028, 0.028, 0.008],
        });
  }
  group.add(boxes(mastParts, steel));
  const lamp = new THREE.MeshBasicNodeMaterial();
  lamp.colorNode = color("#f3f7ff").mul(7);
  group.add(boxes(lamps, lamp));

  // Grandstands with a crowd. One draw call for every spectator; they rise as the car goes by.
  const concrete = new THREE.MeshStandardNodeMaterial({ color: "#30343a", roughness: 0.85 });
  const roofs = new THREE.MeshStandardNodeMaterial({
    color: "#c8ced4",
    roughness: 0.45,
    side: THREE.DoubleSide,
  });
  const steps: typeof posts = [];
  const canopies: typeof posts = [];
  const seats: THREE.Vector3[] = [];
  const rows = 13;
  const depth = 0.036;
  const rise = 0.021;
  const stand = (x0: number, x1: number, s: number) => {
    for (let r = 0; r < rows; r++) {
      const y = 0.075 + r * rise;
      const zr = s * (1.0 + r * depth);
      steps.push({ at: [(x0 + x1) / 2, y / 2, zr], size: [x1 - x0, y, depth] });
      for (let px = x0 + 0.02; px < x1 - 0.01; px += 0.0215)
        seats.push(new THREE.Vector3(px, y, zr));
    }
    canopies.push({
      at: [(x0 + x1) / 2, 0.075 + rows * rise + 0.17, s * (1.0 + rows * depth * 0.58)],
      size: [x1 - x0 + 0.1, 0.008, rows * depth * 0.95],
    });
    for (let px = x0 + 0.1; px < x1; px += 0.75)
      steps.push({ at: [px, 0.27, s * (1.0 + rows * depth + 0.01)], size: [0.014, 0.54, 0.014] });
  };
  stand(-1.6, 4.4, 1);
  stand(5.2, 11.6, 1);
  stand(12.4, trackM + 2.4, 1);
  stand(trackM - 6.2, trackM + 2.4, -1);
  group.add(boxes(steps, concrete), boxes(canopies, roofs));

  const body = new THREE.CapsuleGeometry(0.0056, 0.011, 1, 5).translate(0, 0.0105, 0);
  const head = new THREE.IcosahedronGeometry(0.0042, 0).translate(0, 0.0258, 0);
  const tone = (g: THREE.BufferGeometry, value: number) => {
    const flat = g.index ? g.toNonIndexed() : g;
    flat.setAttribute(
      "skin",
      new THREE.BufferAttribute(
        new Float32Array(flat.getAttribute("position").count).fill(value),
        1,
      ),
    );
    return flat;
  };
  const person = mergeGeometries([tone(body, 0), tone(head, 1)]);
  const fans = new THREE.MeshBasicNodeMaterial();
  const id = hash(instanceIndex);
  const excited = smoothstep(2.6, 0.3, abs(x.sub(carX)))
    .mul(cheer)
    .add(0.12);
  const hop = abs(sin(clock.mul(id.mul(5).add(7)).add(id.mul(40))))
    .mul(excited)
    .mul(0.0085);
  fans.positionNode = positionLocal.add(vec3(0, hop, 0));
  const pick = hash(instanceIndex.add(7));
  const shirt = mix(
    mix(vec3(0.02, 0.24, 0.28), vec3(0.45, 0.46, 0.48), step(0.42, pick)),
    mix(vec3(0.03, 0.035, 0.05), vec3(0.45, 0.05, 0.04), step(0.9, pick)),
    step(0.66, pick),
  );
  const face = mix(vec3(0.32, 0.17, 0.1), vec3(0.09, 0.045, 0.028), hash(instanceIndex.add(31)));
  const light = clamp(normalWorld.y.mul(0.5).add(0.5), 0.12, 1).mul(0.62);
  const flash = step(0.9985, hash(float(instanceIndex).add(floor(clock.mul(9)).mul(131)))).mul(
    excited,
  );
  fans.colorNode = mix(shirt, face, attribute<"float">("skin", "float"))
    .mul(light)
    .add(flash.mul(9));
  const crowd = new THREE.InstancedMesh(person, fans, seats.length);
  const place = new THREE.Matrix4();
  const shade = new THREE.Quaternion();
  let used = 0;
  seats.forEach((seat, i) => {
    const r = Math.abs(Math.sin(i * 127.1) * 43758.5453) % 1;
    if (r > 0.9) return; // some seats stay empty
    place.compose(
      seat.clone().add(new THREE.Vector3((r - 0.45) * 0.008, 0, 0)),
      shade,
      new THREE.Vector3(1, 0.88 + r * 0.26, 1),
    );
    crowd.setMatrixAt(used++, place);
  });
  crowd.count = used;
  crowd.frustumCulled = false;
  group.add(crowd);

  // Pit building on the other side: lit garages below, glass above.
  const pit = new THREE.MeshStandardNodeMaterial({ roughness: 0.35 });
  const bay = fract(x.mul(1 / 0.42));
  const door = smoothstep(0.1, 0.11, bay)
    .mul(smoothstep(0.9, 0.89, bay))
    .mul(smoothstep(0.165, 0.163, positionWorld.y));
  const glass = smoothstep(0.205, 0.207, positionWorld.y)
    .mul(smoothstep(0.31, 0.308, positionWorld.y))
    .mul(smoothstep(0.02, 0.03, fract(x.mul(1 / 0.105))));
  const occupied = hash(floor(x.mul(1 / 0.42)).add(200));
  pit.colorNode = mix(vec3(0.05, 0.053, 0.058), vec3(0.008), max(door, glass));
  pit.emissiveNode = mix(color("#ffe3bd"), color("#cfe3ff"), step(0.5, occupied))
    .mul(door.mul(occupied.mul(0.9).add(0.35)).mul(positionWorld.y.mul(3.2).add(0.25)))
    .add(
      color("#ffd9a8").mul(
        glass.mul(
          hash(floor(x.mul(1 / 0.105)).add(900))
            .pow(2)
            .mul(0.55),
        ),
      ),
    );
  const pitEnd = trackM - 7;
  group.add(
    boxes([{ at: [(pitEnd - 1.6) / 2, 0.18, -1.3], size: [pitEnd + 1.6, 0.36, 0.5] }], pit),
    boxes([{ at: [(pitEnd - 1.6) / 2, 0.366, -1.24], size: [pitEnd + 1.7, 0.012, 0.66] }], roofs),
  );

  // City at night around the circuit: one cylinder, windows from hashes.
  const city = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, fog: false });
  const u = uv().x.mul(210);
  const v = uv().y;
  const tower = floor(u);
  const tall = hash(tower.add(3)).pow(2.2).mul(0.5).add(0.05);
  const isBuilding = step(v, tall).mul(step(0.05, fract(u)));
  const pane = vec2(fract(u).mul(7), v.mul(95));
  const paneOn = step(0.66, hash(floor(pane.x).add(tower.mul(17)).add(floor(pane.y).mul(431))));
  const paneShape = step(0.3, fract(pane.x)).mul(step(0.4, fract(pane.y)));
  const glow = smoothstep(0.9, 0, v);
  const sky = mix(vec3(0.0025, 0.004, 0.01), vec3(0.03, 0.034, 0.055), glow.pow(2.4));
  const windows = mix(color("#ffd4a0"), color("#cfe2ff"), hash(tower)).mul(
    paneOn.mul(paneShape).mul(0.42),
  );
  city.colorNode = mix(sky, vec3(0.004, 0.005, 0.009).add(windows), isBuilding);
  const skyline = new THREE.Mesh(new THREE.CylinderGeometry(30, 30, 15, 96, 1, true), city);
  skyline.position.set(mid, 7.3, 0);
  group.add(skyline);

  // Start and finish gantries.
  const truss = (gx: number, h: number) => {
    const parts: typeof posts = [];
    for (const s of [-1, 1]) {
      for (const dx of [-0.02, 0.02])
        parts.push({ at: [gx + dx, h / 2, s * (ROAD + 0.11)], size: [0.007, h, 0.007] });
      for (let y = 0.03; y < h; y += 0.045)
        parts.push({ at: [gx, y, s * (ROAD + 0.11)], size: [0.04, 0.004, 0.004] });
    }
    for (const dy of [0, 0.045])
      for (const dx of [-0.02, 0.02])
        parts.push({ at: [gx + dx, h + dy, 0], size: [0.007, 0.007, 2 * ROAD + 0.24] });
    for (let pz = -ROAD - 0.08; pz < ROAD + 0.1; pz += 0.045)
      parts.push({ at: [gx, h + 0.0225, pz], size: [0.004, 0.045, 0.004] });
    return parts;
  };
  const startX = 0.5;
  const startH = 0.235;
  const finishX = trackM + 0.1;
  const finishH = 0.27;
  group.add(boxes([...truss(startX, startH), ...truss(finishX, finishH)], steel));
  const sign = (map: THREE.Texture, w: number, h: number, bright: number) => {
    const m = new THREE.MeshBasicNodeMaterial({ side: THREE.FrontSide });
    m.colorNode = texture(map, uv()).rgb.mul(bright);
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
    mesh.rotation.y = -Math.PI / 2; // faces the oncoming cars
    return mesh;
  };
  const finishSign = sign(
    lettering("FINISH", { w: 1024, h: 160, ink: "#0c0d0f", ground: "#f2f4f6", size: 128 }),
    0.5,
    0.078,
    0.9,
  );
  finishSign.position.set(finishX - 0.026, finishH + 0.024, 0);
  const back = sign(
    lettering("VELOIRA", { w: 1024, h: 160, ink: "#f4f6f8", ground: "#087684", size: 128 }),
    0.5,
    0.078,
    0.8,
  );
  back.rotation.y = Math.PI / 2;
  back.position.set(finishX + 0.026, finishH + 0.024, 0);
  group.add(finishSign, back);

  const housing = new THREE.MeshStandardNodeMaterial({ color: "#08090a", roughness: 0.5 });
  const pods: typeof posts = [];
  for (let i = 0; i < 5; i++)
    pods.push({
      at: [startX - 0.026, startH + 0.004, (i - 2) * 0.052],
      size: [0.014, 0.088, 0.04],
    });
  group.add(boxes(pods, housing));
  const lit = uniform(0);
  const bulb = new THREE.MeshBasicNodeMaterial();
  const column = floor(float(instanceIndex).div(2));
  bulb.colorNode = mix(vec3(0.03, 0.004, 0.004), vec3(9, 0.32, 0.2), step(column.add(0.5), lit));
  const bulbs = new THREE.InstancedMesh(new THREE.CircleGeometry(0.0135, 24), bulb, 10);
  const m4 = new THREE.Matrix4();
  for (let i = 0; i < 10; i++)
    bulbs.setMatrixAt(
      i,
      m4
        .makeRotationY(-Math.PI / 2)
        .setPosition(
          startX - 0.034,
          startH + 0.004 + (i % 2 ? 0.021 : -0.021),
          (Math.floor(i / 2) - 2) * 0.052,
        ),
    );
  group.add(bulbs);

  // Foam stop past the line, where these cars really end their run.
  group.add(
    boxes(
      [{ at: [trackM + 2.2, 0.06, 0], size: [0.24, 0.12, 0.5] }],
      new THREE.MeshStandardNodeMaterial({ color: "#1b3a6b", roughness: 0.95 }),
    ),
  );

  return {
    group,
    uniforms: { clock, cheer, carX, wet, drops },
    lights: (n) => {
      lit.value = n;
    },
    masts,
    dispose() {
      mirror.dispose();
      for (const map of [board, dark]) map.dispose();
    },
  };
}
