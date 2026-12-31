import * as THREE from "three";
import { Apart } from "./apart";
import { screen } from "./ink";
import { Machine } from "./machine";

/** Both drawings share one canvas: only one of them is ever seen. */
export class Drawings {
  private gl: THREE.WebGLRenderer;
  private wide = 1;
  private high = 1;

  private constructor(canvas: HTMLCanvasElement, readonly machine: Machine, readonly apart: Apart) {
    this.gl = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.gl.setClearColor(0, 0);
    this.gl.outputColorSpace = THREE.LinearSRGBColorSpace; // the tones are chosen as they are seen
    THREE.ColorManagement.enabled = false;
  }
  static async load(canvas: HTMLCanvasElement, base: string): Promise<Drawings> {
    THREE.ColorManagement.enabled = false;
    const [m, a] = await Promise.all([Machine.load(base), Apart.load(base)]);
    return new Drawings(canvas, m, a);
  }
  size(w: number, h: number): void {
    const r = Math.min(2, devicePixelRatio);
    [this.wide, this.high] = [w, h];
    this.gl.setPixelRatio(r);
    this.gl.setSize(w, h, false);
    screen.value.set(w, h);
  }
  get aspect(): number { return this.wide / this.high; }
  get tall(): boolean { return this.wide < this.high * 1.05; }

  drawMachine(at: number, gone: number, now: number): void {
    this.machine.still(false);
    this.machine.pose(at, gone, now, this.aspect, this.tall);
    this.gl.setScissorTest(false);
    this.gl.setViewport(0, 0, this.wide, this.high);
    this.gl.render(this.machine.scene, this.machine.camera);
  }
  /** Where the picture of the film lies on the screen: left, top, width and height. */
  drawStill(x: number, y: number, w: number, h: number): void {
    this.machine.still(true);
    this.gl.setViewport(x, this.high - y - h, w, h);
    screen.value.set(w, h);
    this.gl.render(this.machine.scene, this.machine.match);
    screen.value.set(this.wide, this.high);
  }
  drawApart(now: number, dt: number): void {
    this.apart.pose(now, dt, this.aspect, this.tall);
    this.gl.setViewport(0, 0, this.wide, this.high);
    this.gl.render(this.apart.scene, this.apart.camera);
  }
  clear(): void { this.gl.clear(); }
}
