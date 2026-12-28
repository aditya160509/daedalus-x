import * as THREE from "three/webgpu";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

/**
 * One WebGPU stage (WebGL2 where WebGPU is missing): renderer, camera, orbit controls, resize,
 * adaptive resolution and a loop that stops when the canvas is off screen or the tab is hidden.
 */
export interface Stage {
  renderer: THREE.WebGPURenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  backend: "WebGPU" | "WebGL2";
  /**
   * Calls `frame` up to 60 times a second and `render` only when `frame` says something moved, the
   * camera moved or `redraw` was called. A still picture costs no GPU time.
   */
  start: (
    frame: (dt: number, elapsed: number) => boolean,
    render: () => void,
    /** Frames a second while nobody moves the camera; 60 unless given. */
    restRate?: number,
  ) => void;
  /** Something changed outside the frame callback: draw again. */
  redraw: () => void;
  /** Glide the camera to a pose; any drag or pinch hands control back to the user. */
  flyTo: (position: THREE.Vector3Like, target: THREE.Vector3Like, seconds?: number) => void;
  dispose: () => void;
}

const MAX_PIXEL_RATIO = 1.25; // with 4x edge smoothing; 1.75 cost twice the GPU time
const MIN_PIXEL_RATIO = 0.75;

export async function createStage(canvas: HTMLCanvasElement): Promise<Stage> {
  const renderer = new THREE.WebGPURenderer({
    canvas,
    antialias: true,
    powerPreference: "high-performance",
  });
  await renderer.init();
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const backend = "isWebGPUBackend" in renderer.backend ? "WebGPU" : "WebGL2";

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 60);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;

  let still = 0;
  let draw: (() => void) | null = null;
  let running = false;
  let sized = "";
  let pixelRatio = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO);
  const resize = () => {
    const box = canvas.parentElement?.getBoundingClientRect();
    if (!box || box.width < 2 || box.height < 2) return;
    // Coming back to a page changes nothing here, and setting a size again would blank the picture.
    const size = `${box.width}x${box.height}@${pixelRatio}`;
    if (size === sized) return;
    sized = size;
    renderer.setPixelRatio(pixelRatio);
    renderer.setSize(box.width, box.height, false);
    camera.aspect = box.width / box.height;
    camera.updateProjectionMatrix();
    still = 0;
    // A new size blanks the canvas, so fill it before the browser paints: no black flash while a
    // window or panel is resized. A page being opened is shown first and drawn on the next frame.
    if (running) draw?.();
  };
  const sizes = new ResizeObserver(resize);
  if (canvas.parentElement) sizes.observe(canvas.parentElement);
  resize();

  // A plain wheel scrolls the page; pinch or cmd/ctrl + wheel zooms, unless there is nothing to scroll.
  const onWheel = (event: WheelEvent) => {
    controls.enableZoom =
      event.ctrlKey ||
      event.metaKey ||
      document.documentElement.scrollHeight <= window.innerHeight + 1 ||
      document.fullscreenElement?.contains(canvas) === true;
  };
  canvas.addEventListener("wheel", onWheel, { capture: true, passive: true });

  let flight: {
    fromPosition: THREE.Vector3;
    fromTarget: THREE.Vector3;
    toPosition: THREE.Vector3;
    toTarget: THREE.Vector3;
    seconds: number;
    t: number;
  } | null = null;
  controls.addEventListener("start", () => {
    flight = null;
    handled = true;
  });

  let visible = true;
  const seen = new IntersectionObserver(([entry]) => {
    visible = entry?.isIntersecting ?? true;
    sync();
  });
  seen.observe(canvas);
  document.addEventListener("visibilitychange", sync);

  let step: ((dt: number, elapsed: number) => boolean) | null = null;
  let last = 0;
  let elapsed = 0;
  let restRate = 60;
  let handled = false; // the camera moved on the last frame, or a drag is under way
  let slowFrames = 0;
  let fastFrames = 0;

  function loop(now: number) {
    const raw = (now - last) / 1000;
    const rate = handled || flight ? 60 : restRate;
    if (raw < 0.8 / rate) return; // the screen may refresh faster than we need to draw
    last = now;
    const dt = Math.min(raw, 1 / 24);
    elapsed += dt;
    if (flight) {
      flight.t = Math.min(1, flight.t + dt / flight.seconds);
      const e = flight.t < 0.5 ? 4 * flight.t ** 3 : 1 - (-2 * flight.t + 2) ** 3 / 2;
      camera.position.lerpVectors(flight.fromPosition, flight.toPosition, e);
      controls.target.lerpVectors(flight.fromTarget, flight.toTarget, e);
      if (flight.t >= 1) flight = null;
    }
    const cameraMoved = controls.update() || flight !== null;
    handled = cameraMoved;
    const moved = step?.(dt, elapsed) ?? false;
    // A few extra frames let mirrors and occlusion settle after the last change.
    still = moved || cameraMoved ? 0 : still + 1;
    if (still > 4) return;
    draw?.();
    // Trade resolution for frame rate in steps, slowly enough not to flicker between two levels.
    if (raw > 1.6 / rate && raw < 0.25) slowFrames++;
    else if (raw < 1.1 / rate) fastFrames++;
    if (slowFrames > 45 && pixelRatio > MIN_PIXEL_RATIO) {
      pixelRatio = Math.max(MIN_PIXEL_RATIO, pixelRatio * 0.85);
      slowFrames = 0;
      fastFrames = 0;
      resize();
    } else if (fastFrames > 240) slowFrames = fastFrames = 0;
  }

  function sync() {
    const should = visible && !document.hidden && draw != null;
    if (should === running) return;
    running = should;
    last = performance.now();
    void renderer.setAnimationLoop(should ? loop : null);
  }

  return {
    renderer,
    scene,
    camera,
    controls,
    backend,
    start(frame, render, rest = 60) {
      still = 0;
      restRate = rest;
      step = frame;
      draw = render;
      sync();
      // Made behind another page: draw once now, so the shaders are ready when the page is shown.
      if (!running && !document.hidden) {
        frame(0, 0);
        render();
      }
    },
    redraw() {
      still = 0;
    },
    flyTo(position, target, seconds = 1.4) {
      const toPosition = new THREE.Vector3().copy(position);
      const toTarget = new THREE.Vector3().copy(target);
      if (seconds <= 0) {
        camera.position.copy(toPosition);
        controls.target.copy(toTarget);
        controls.update();
        return;
      }
      flight = {
        fromPosition: camera.position.clone(),
        fromTarget: controls.target.clone(),
        toPosition,
        toTarget,
        seconds,
        t: 0,
      };
    },
    dispose() {
      draw = null;
      sync();
      document.removeEventListener("visibilitychange", sync);
      canvas.removeEventListener("wheel", onWheel, { capture: true });
      sizes.disconnect();
      seen.disconnect();
      controls.dispose();
      scene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return;
        object.geometry.dispose();
        for (const material of Array.isArray(object.material) ? object.material : [object.material])
          material.dispose();
      });
      void renderer.dispose();
    },
  };
}
