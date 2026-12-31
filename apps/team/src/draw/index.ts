import * as THREE from "three";
import { Apart } from "./apart";
import { Desk } from "./desk";
import { screen } from "./ink";
import { Machine } from "./machine";

/** The drawings and the desk share one canvas and one renderer: only one of them is ever seen. */
export class Drawings {
  private gl: THREE.WebGLRenderer;
  private wide = 1;
  private high = 1;
  desk: Desk | undefined;
  /** What was drawn last is no longer true: size, or another scene. */
  stale = true;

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
    const r = Math.min(matchMedia("(hover: none)").matches ? 1.5 : 2, devicePixelRatio);
    this.stale = true;
    [this.wide, this.high] = [w, h];
    this.gl.setPixelRatio(r);
    this.gl.setSize(w, h, false);
    screen.value.set(w, h);
  }
  get aspect(): number { return this.wide / this.high; }
  get tall(): boolean { return this.wide < this.high * 1.05; }

  drawMachine(at: number, gone: number, now: number): void {
    this.machine.pose(at, gone, now, this.aspect, this.tall);
    this.gl.setScissorTest(false);
    this.gl.setViewport(0, 0, this.wide, this.high);
    this.gl.render(this.machine.scene, this.machine.camera);
  }
  async loadDesk(base: string, plate: HTMLCanvasElement): Promise<void> {
    this.desk = await Desk.load(base, this.gl, plate);
    this.gl.shadowMap.enabled = true;
    this.gl.shadowMap.type = THREE.PCFSoftShadowMap;
    this.stale = true;
  }
  /** Where the picture lies on the screen: left, top, width and height. */
  drawDesk(x: number, y: number, w: number, h: number): void {
    if (!this.desk) return;
    this.gl.outputColorSpace = THREE.SRGBColorSpace;
    this.gl.toneMapping = THREE.AgXToneMapping;
    this.gl.toneMappingExposure = 1.25;
    this.gl.setViewport(x, this.high - y - h, w, h);
    this.gl.render(this.desk.scene, this.desk.camera);
    this.gl.outputColorSpace = THREE.LinearSRGBColorSpace;
    this.gl.toneMapping = THREE.NoToneMapping;
  }
  get calls(): object { return { ...this.gl.info.render, ...this.gl.info.memory }; }
  drawApart(now: number, dt: number): void {
    this.apart.pose(now, dt, this.aspect, this.tall);
    this.gl.setViewport(0, 0, this.wide, this.high);
    this.gl.render(this.apart.scene, this.apart.camera);
  }
  clear(): void { this.gl.clear(); }
}
