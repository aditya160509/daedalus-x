import * as THREE from "three/webgpu";
import {
  abs,
  cameraPosition,
  color,
  fract,
  fwidth,
  length,
  min,
  normalLocal,
  oneMinus,
  positionLocal,
  positionWorld,
  smoothstep,
  uv,
  vec2,
} from "three/tsl";
import type { LoadedModel } from "@/lib/gltf";
import { partName } from "@/lib/names";
import {
  dimensionLines,
  explodeOffset,
  measure,
  nearestVertex,
  type Vec3,
} from "@/components/viewer/design/designMath";
import type { DeviationRender } from "@/components/viewer/design/deviation";
import type {
  CameraPose,
  Frame,
  MeasurePoint,
  MeasureState,
} from "@/components/viewer/design/types";
import type { CameraPreset } from "@/components/viewer/types";
import { smoothNormals } from "../smoothNormals";
import { createStage } from "../stage";
import { studioEnvironment } from "../studioLight";
import {
  ENGINEERING_BACKGROUND,
  partMaterial,
  STUDIO_BACKGROUND,
  STUDIO_BOXES,
  type ViewMode,
} from "./looks";
import { label } from "./label";

/** Where the camera stands for each view. The nose points to -x and up is +y. */
const DIRECTIONS = {
  iso: [-1, 0.42, 1.05],
  front: [-1, 0.08, 0.001],
  side: [0.001, 0.08, 1],
  top: [0.001, 1, 0.001],
  rear: [1, 0.08, 0.001],
  right: [0.001, 0.08, -1],
  bottom: [0.001, -1, 0.001],
} satisfies Record<CameraPreset | "rear" | "right" | "bottom", Vec3>;
export type DesignView = keyof typeof DIRECTIONS;

const TURNTABLE_RAD_PER_S = (6 * Math.PI) / 180;
const SNAPSHOT_SCALE = 2;
const ACCENT = "#5b8cff";
const CLICK_SLOP_PX = 5;

export interface DesignHandlers {
  onSelect: (uuid: string | null) => void;
  onMeasurePoint: (point: MeasurePoint) => void;
  onPose: (pose: CameraPose) => void;
  /** The camera turned: its rotation as a CSS matrix for the view cube. */
  onTurn: (matrix: string) => void;
}

export interface Design {
  setMode: (mode: ViewMode) => void;
  setHidden: (hidden: ReadonlySet<string> | undefined) => void;
  setSelected: (uuid: string | null) => void;
  setExplode: (amount: number, jump: boolean) => void;
  /** Cut position from nose (0) to tail (1), or null for the whole car. */
  setSection: (position: number | null) => void;
  setDimensions: (on: boolean) => void;
  setMeasure: (state: MeasureState | null) => void;
  setMeasuring: (on: boolean) => void;
  setDeviation: (data: DeviationRender | null) => void;
  setTurntable: (on: boolean) => void;
  view: (view: DesignView, jump: boolean) => void;
  setPose: (pose: CameraPose) => void;
  snapshot: () => string | null;
  dispose: () => void;
}

const isMesh = (object: THREE.Object3D): object is THREE.Mesh => object instanceof THREE.Mesh;

function niceStep(raw: number): number {
  if (!(raw > 0)) return 1;
  const p = 10 ** Math.floor(Math.log10(raw));
  const f = raw / p;
  return (f < 2 ? 1 : f < 5 ? 2 : 5) * p;
}

function release(object: THREE.Object3D) {
  object.removeFromParent();
  object.traverse((o) => {
    if (!("geometry" in o || o instanceof THREE.Sprite)) return;
    const drawn = o as THREE.Mesh;
    if (!(o instanceof THREE.Sprite)) drawn.geometry.dispose();
    for (const material of [drawn.material].flat()) {
      if ("map" in material && material.map instanceof THREE.Texture) material.map.dispose();
      material.dispose();
    }
  });
}

/** The design viewer on the shared WebGPU stage. It shows a display mesh, not canonical CAD. */
export async function createDesign(
  canvas: HTMLCanvasElement,
  model: LoadedModel,
  frame: Frame,
  handlers: DesignHandlers,
  /** Move the car left of centre to clear the parts list. */
  makeRoom: boolean,
): Promise<Design> {
  const stage = await createStage(canvas);
  const { scene, camera, controls, renderer } = stage;
  const size = frame.radius * 2;
  const centre = new THREE.Vector3(...frame.center);
  const floorY = model.bounds.min[1];
  renderer.toneMappingExposure = 1.25;
  camera.fov = 35;
  camera.near = 0.001;
  camera.far = 100;
  controls.minDistance = frame.radius * 0.45;
  controls.maxDistance = frame.radius * 18;
  const pose = (view: DesignView) =>
    new THREE.Vector3(...DIRECTIONS[view])
      .normalize()
      .multiplyScalar(frame.radius * 3.5)
      .add(centre);

  // --- the car: parts can be cut, hidden, moved apart, outlined -----------------------------------
  const cut = new THREE.ClippingGroup();
  const plane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
  cut.clippingPlanes = [plane];
  cut.enabled = false;
  cut.clipShadows = true;
  cut.add(model.scene);
  scene.add(cut);
  const meshes: THREE.Mesh[] = [];
  model.scene.traverse((o) => {
    if (isMesh(o)) meshes.push(o);
  });
  // Seen through the cut, the inside of a skin is drawn in one flat colour, so the car looks solid.
  const inside = new THREE.MeshBasicNodeMaterial({ color: "#4a4d57", side: THREE.BackSide });
  const linings = meshes.map((mesh) => {
    mesh.castShadow = mesh.receiveShadow = true;
    const lining = new THREE.Mesh(mesh.geometry, inside);
    lining.raycast = () => {};
    lining.visible = false;
    mesh.add(lining);
    return lining;
  });
  const parts = model.parts
    .filter((part) => part.depth === 0)
    .flatMap((part) => {
      const node = model.scene.getObjectByProperty("uuid", part.uuid);
      return node ? [{ part, node, base: node.position.clone() }] : [];
    });
  let explode = 0;
  let jump = true;
  const goal = new THREE.Vector3();

  // --- surroundings -------------------------------------------------------------------------------
  const studio = new THREE.Group();
  const engineering = new THREE.Group();
  scene.add(studio, engineering);
  const environment = studioEnvironment(renderer, STUDIO_BOXES, 0);
  const shadowLight = (position: Vec3, intensity: number, blur: number) => {
    const light = new THREE.DirectionalLight("#ffffff", intensity);
    light.position.set(...position);
    light.target.position.copy(centre);
    light.castShadow = true;
    light.shadow.mapSize.set(2048, 2048);
    light.shadow.radius = blur;
    light.shadow.bias = -0.0004;
    light.shadow.normalBias = size * 0.003;
    Object.assign(light.shadow.camera, {
      left: -size,
      right: size,
      top: size,
      bottom: -size,
      near: size * 0.5,
      far: size * 5,
    });
    studio.add(light, light.target);
  };
  const [cx, , cz] = frame.center;
  // The key gives shadows from part to part; the one overhead grounds the car.
  shadowLight([cx + size * 0.6, floorY + size * 2, cz + size * 0.9], 1.5, 5);
  shadowLight([cx, floorY + size * 2.5, cz + 0.001], 0.5, 8);
  const flat = (geometry: THREE.BufferGeometry, material: THREE.Material, height: number) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.set(cx, floorY + height, cz);
    return mesh;
  };
  // A pool of light that fades into the backdrop, so there is no horizon.
  const pool = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
  pool.colorNode = color("#8d97a3");
  pool.opacityNode = smoothstep(1, 0, length(uv().mul(2).sub(1)))
    .pow(2.2)
    .mul(0.09);
  studio.add(flat(new THREE.CircleGeometry(size * 5, 96), pool, -0.0004));
  const shade = flat(
    new THREE.PlaneGeometry(size * 4, size * 4),
    new THREE.ShadowNodeMaterial({ transparent: true, opacity: 0.6, depthWrite: false }),
    -0.0002,
  );
  shade.receiveShadow = true;
  studio.add(shade);

  const sun = new THREE.DirectionalLight("#ffffff", 1.6);
  sun.position.set(5, 8, 5);
  const fill = new THREE.DirectionalLight("#9ec9ff", 0.6);
  fill.position.set(-6, 3, -4);
  const grid = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
  const lines = (step: number) => {
    const at = positionWorld.xz.div(step);
    const line = abs(fract(at.sub(0.5)).sub(0.5)).div(fwidth(at));
    return oneMinus(min(min(line.x, line.y), 1));
  };
  const cell = niceStep(size / 10);
  grid.colorNode = color("#5a5a62");
  grid.opacityNode = lines(cell)
    .mul(0.35)
    .add(lines(cell * 5).mul(0.6))
    .mul(smoothstep(size * 6, size, length(positionWorld.xz.sub(vec2(cx, cz)))));
  engineering.add(
    new THREE.HemisphereLight("#dfe8f2", "#151a20", 0.9),
    sun,
    fill,
    flat(new THREE.PlaneGeometry(size * 14, size * 14), grid, -0.0001),
  );

  let edges: THREE.LineSegments[] = [];
  const setMode = (mode: ViewMode) => {
    studio.visible = mode === "studio";
    engineering.visible = mode === "engineering";
    scene.environment = mode === "studio" ? environment : null;
    scene.background = new THREE.Color(
      mode === "studio" ? STUDIO_BACKGROUND : ENGINEERING_BACKGROUND,
    );
    for (const mesh of meshes) {
      for (const old of [mesh.material].flat()) old.dispose();
      mesh.material = partMaterial(mesh, mode);
    }
    edges.forEach(release);
    edges =
      mode === "studio"
        ? []
        : meshes.map((mesh) => {
            const line = new THREE.LineSegments(
              new THREE.EdgesGeometry(mesh.geometry, 20),
              new THREE.LineBasicNodeMaterial({ color: ACCENT, transparent: true, opacity: 0.55 }),
            );
            line.raycast = () => {};
            mesh.add(line);
            return line;
          });
    stage.redraw();
  };

  // --- selection: an outline that keeps its width on screen, so the part keeps its own colour -----
  const outline = new THREE.MeshBasicNodeMaterial({ color: ACCENT, side: THREE.BackSide });
  outline.toneMapped = false;
  outline.positionNode = positionLocal.add(
    normalLocal.mul(length(cameraPosition.sub(positionWorld)).mul(0.0022)),
  );
  let outlines: THREE.Mesh[] = [];
  let tag: { sprite: THREE.Sprite; entry: (typeof parts)[number] } | null = null;
  const setSelected = (uuid: string | null) => {
    for (const shell of outlines) {
      shell.removeFromParent();
      shell.geometry.dispose();
    }
    outlines = [];
    if (tag) release(tag.sprite);
    tag = null;
    const chosen = uuid ? model.scene.getObjectByProperty("uuid", uuid) : undefined;
    chosen?.traverse((o) => {
      if (!isMesh(o) || !meshes.includes(o)) return;
      const shell = new THREE.Mesh(smoothNormals(o.geometry.clone(), Math.PI), outline);
      shell.raycast = () => {};
      outlines.push(shell);
    });
    // Added after the walk: adding while walking would visit the new shells too.
    const owners = meshes.filter((mesh) => {
      let at: THREE.Object3D | null = mesh;
      while (at && at !== chosen) at = at.parent;
      return chosen !== undefined && at === chosen;
    });
    owners.forEach((mesh, i) => mesh.add(outlines[i]));
    const entry = parts.find((p) => p.part.uuid === uuid);
    if (entry) {
      const longest = Math.max(model.extents.x, model.extents.y, model.extents.z);
      tag = { sprite: label(partName(entry.part.label), longest * 0.035, "#d4d4d8"), entry };
      scene.add(tag.sprite);
    }
    stage.redraw();
  };

  // --- drawings over the car ----------------------------------------------------------------------
  const line = (a: Vec3, b: Vec3, material: THREE.Material) => {
    const geometry = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(...a),
      new THREE.Vector3(...b),
    ]);
    const drawn = new THREE.Line(geometry, material);
    drawn.computeLineDistances();
    return drawn;
  };
  const halfway = (a: Vec3, b: Vec3) =>
    new THREE.Vector3(...a).add(new THREE.Vector3(...b)).multiplyScalar(0.5);
  /** Swaps one drawing for another and frees the old one. */
  const layer = () => {
    let shown: THREE.Object3D | null = null;
    return (next: THREE.Object3D | null) => {
      if (shown) release(shown);
      shown = next;
      if (next) scene.add(next);
      stage.redraw();
    };
  };
  const showDimensions = layer();
  const showMeasure = layer();
  const showDeviation = layer();

  const dimensions = () => {
    const group = new THREE.Group();
    const paint = "#c9ced6";
    const tip = frame.radius * 0.035;
    for (const d of dimensionLines(model.bounds.min, model.bounds.max)) {
      group.add(line(d.start, d.end, new THREE.LineBasicNodeMaterial({ color: paint })));
      const along = new THREE.Vector3(...d.end).sub(new THREE.Vector3(...d.start)).normalize();
      for (const [at, sign] of [
        [d.start, -1],
        [d.end, 1],
      ] as const) {
        const arrow = new THREE.Mesh(
          new THREE.ConeGeometry(tip * 0.35, tip, 8),
          new THREE.MeshBasicNodeMaterial({ color: paint }),
        );
        arrow.position.set(...at);
        arrow.quaternion.setFromUnitVectors(
          new THREE.Vector3(0, 1, 0),
          along.clone().multiplyScalar(sign),
        );
        group.add(arrow);
      }
      const text = label(`${(d.value * 1000).toFixed(1)} mm`, frame.radius * 0.055, paint);
      text.position.copy(halfway(d.start, d.end));
      group.add(text);
    }
    return group;
  };

  const measurement = ({ a, b }: MeasureState) => {
    const group = new THREE.Group();
    const paint = "#f5a524";
    for (const end of b ? [a, b] : [a]) {
      const dot = new THREE.Mesh(
        new THREE.SphereGeometry(0.0016, 12, 12),
        new THREE.MeshBasicNodeMaterial({ color: paint }),
      );
      dot.position.set(...end.point);
      group.add(dot);
    }
    if (b) {
      const { distance } = measure(a.point, b.point);
      const text = label(
        `${(distance * 1000).toFixed(1)} mm`,
        Math.max(distance * 0.06, 0.004),
        paint,
      );
      text.position.copy(halfway(a.point, b.point));
      const dashes = { color: paint, dashSize: 0.004, gapSize: 0.002, depthTest: false };
      group.add(line(a.point, b.point, new THREE.LineDashedNodeMaterial(dashes)), text);
    }
    return group;
  };

  /** Coloured specks on the surface. WebGPU draws a point as one pixel, so each is a small solid. */
  const deviations = (data: DeviationRender) => {
    const count = data.positions.length / 3;
    const specks = new THREE.InstancedMesh(
      new THREE.OctahedronGeometry(Math.max(frame.radius * 0.004, 0.002) / 2),
      new THREE.MeshBasicNodeMaterial({ transparent: true, opacity: 0.9 }),
      count,
    );
    const at = new THREE.Matrix4();
    for (let i = 0; i < count; i++)
      specks.setMatrixAt(
        i,
        at.makeTranslation(new THREE.Vector3().fromArray(data.positions, 3 * i)),
      );
    specks.instanceColor = new THREE.InstancedBufferAttribute(data.colors, 3);
    specks.frustumCulled = false;
    return specks;
  };

  // --- pointer: a click picks a part or a point; a drag is the camera's ---------------------------
  const ray = new THREE.Raycaster();
  let measuring = false;
  let pressed: [number, number] | null = null;
  const onDown = (event: PointerEvent) => {
    pressed = [event.clientX, event.clientY];
  };
  const onUp = (event: PointerEvent) => {
    const from = pressed;
    pressed = null;
    if (!from || Math.hypot(event.clientX - from[0], event.clientY - from[1]) > CLICK_SLOP_PX)
      return;
    const box = canvas.getBoundingClientRect();
    const at = new THREE.Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1,
      1 - ((event.clientY - box.top) / box.height) * 2,
    );
    ray.setFromCamera(at, camera);
    const shown = (object: THREE.Object3D | null): boolean =>
      object === null || (object.visible && shown(object.parent));
    const hit = ray
      .intersectObjects(meshes, false)
      .find((h) => shown(h.object) && (!cut.enabled || plane.distanceToPoint(h.point) >= 0));
    if (!hit || !isMesh(hit.object)) {
      if (!measuring) handlers.onSelect(null);
      return;
    }
    if (measuring) {
      const { point } = nearestVertex(worldVertices(hit.object), hit.point.toArray());
      handlers.onMeasurePoint({ point, meshUuid: hit.object.uuid });
      return;
    }
    let owner: THREE.Object3D | null = hit.object;
    while (owner && !parts.some((p) => p.node === owner)) owner = owner.parent;
    handlers.onSelect((owner ?? hit.object).uuid);
  };
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointerup", onUp);

  // --- camera -------------------------------------------------------------------------------------
  let following = false; // the pose came from the other half of a comparison: do not send it back
  const report = () => {
    camera.updateMatrixWorld();
    const e = camera.matrixWorldInverse.elements;
    // CSS y points down, so the y row and column change sign.
    const m = [e[0], -e[1], e[2], 0, -e[4], e[5], -e[6], 0, e[8], -e[9], e[10], 0, 0, 0, 0, 1];
    handlers.onTurn(`matrix3d(${m.map((v) => v.toFixed(5)).join(",")})`);
    if (!following)
      handlers.onPose({ position: camera.position.toArray(), target: controls.target.toArray() });
  };
  controls.addEventListener("change", report);
  let turntable = false;
  const up = new THREE.Vector3(0, 1, 0);
  let room = "";
  const fitRoom = () => {
    const [w, h] = [canvas.clientWidth, canvas.clientHeight];
    const key = `${w}x${h}`;
    if (key === room || !w || !h) return;
    room = key;
    // The parts list covers the right side, so the car sits in the middle of what is left.
    if (makeRoom && w > 800) camera.setViewOffset(w, h, 135, 20, w, h);
    else camera.clearViewOffset();
  };

  camera.position.copy(pose("iso"));
  controls.target.copy(centre);
  controls.update();

  const moveParts = (dt: number) => {
    let moved = false;
    let sunk = 0;
    for (const { part, node, base } of parts) {
      sunk = Math.min(sunk, node.position.y - base.y);
      goal.set(...explodeOffset(part.centroid, model.bounds.center, explode)).add(base);
      if (node.position.distanceToSquared(goal) < 1e-12) continue;
      node.position.lerp(goal, jump ? 1 : 1 - Math.exp(-dt * 9));
      moved = true;
    }
    // Parts pulled apart downwards take the floor with them.
    studio.position.y = engineering.position.y = sunk;
    if (tag) {
      const { sprite, entry } = tag;
      sprite.visible = explode > 0.3;
      sprite.position
        .set(...entry.part.centroid)
        .add(entry.node.position)
        .sub(entry.base);
    }
    return moved;
  };
  stage.start(
    (dt) => {
      fitRoom();
      if (turntable) {
        const arm = camera.position.clone().sub(controls.target);
        camera.position.copy(controls.target).add(arm.applyAxisAngle(up, TURNTABLE_RAD_PER_S * dt));
        controls.update();
      }
      return moveParts(dt) || turntable;
    },
    () => renderer.render(scene, camera),
  );

  return {
    setMode,
    setSelected,
    setHidden(hidden) {
      for (const part of model.parts) {
        const node = model.scene.getObjectByProperty("uuid", part.uuid);
        if (node) node.visible = !hidden?.has(part.uuid);
      }
      stage.redraw();
    },
    setExplode(amount, now) {
      explode = amount;
      jump = now;
      stage.redraw();
    },
    setSection(position) {
      cut.enabled = position !== null;
      for (const lining of linings) lining.visible = position !== null;
      if (position !== null) {
        const [from, to] = [model.bounds.min[0], model.bounds.max[0]];
        plane.constant = from + (to - from) * position;
      }
      stage.redraw();
    },
    setDimensions: (on) => showDimensions(on ? dimensions() : null),
    setMeasure: (state) => showMeasure(state && measurement(state)),
    setMeasuring(on) {
      measuring = on;
    },
    setDeviation: (data) => showDeviation(data && deviations(data)),
    setTurntable(on) {
      turntable = on;
      stage.redraw();
    },
    view(view, now) {
      stage.flyTo(pose(view), centre, now ? 0 : 0.7);
      stage.redraw();
    },
    setPose({ position, target }) {
      following = true;
      camera.position.set(...position);
      controls.target.set(...target);
      controls.update();
      following = false;
      stage.redraw();
    },
    snapshot() {
      const before = renderer.getPixelRatio();
      if (!canvas.clientWidth || !canvas.clientHeight) return null;
      try {
        renderer.setPixelRatio(SNAPSHOT_SCALE);
        renderer.render(scene, camera);
        return canvas.toDataURL("image/png");
      } finally {
        renderer.setPixelRatio(before);
        renderer.render(scene, camera);
      }
    },
    dispose() {
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointerup", onUp);
      controls.removeEventListener("change", report);
      setSelected(null);
      edges.forEach(release);
      for (const lining of linings) lining.removeFromParent();
      for (const { node, base } of parts) node.position.copy(base);
      for (const mesh of meshes) mesh.visible = true;
      // The loaded model outlives this canvas: another view may show it next.
      model.scene.removeFromParent();
      inside.dispose();
      outline.dispose();
      environment.dispose();
      stage.dispose();
    },
  };
}

/** World-space vertices of a display mesh, including the current exploded offset. */
function worldVertices(mesh: THREE.Mesh): Float32Array {
  const position = mesh.geometry.getAttribute("position");
  const out = new Float32Array(position.count * 3);
  const vertex = new THREE.Vector3();
  mesh.updateWorldMatrix(true, false);
  for (let i = 0; i < position.count; i++)
    vertex
      .fromBufferAttribute(position, i)
      .applyMatrix4(mesh.matrixWorld)
      .toArray(out, 3 * i);
  return out;
}
