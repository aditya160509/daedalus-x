import * as THREE from "three/webgpu";

/** Things everybody has held, at their real size, to show how small the car is. */
export class Desk {
  readonly object = new THREE.Group();
  private things: { o: THREE.Object3D; y: number; from: number; turn: number }[] = [];

  constructor() {
    this.add(this.ruler(), 0.012, 0, 0);
    this.add(this.pencil(), 0.042, 0.16, 0.5);
    this.add(this.coin(), 0.011, 0.3, 1.2);
  }

  private add(o: THREE.Object3D, y: number, from: number, turn: number): void {
    this.things.push({ o, y, from, turn });
    this.object.add(o);
  }

  private ruler(): THREE.Object3D {
    const c = document.createElement("canvas");
    c.width = 2048;
    c.height = 214;
    const g = c.getContext("2d");
    if (g) {
      g.fillStyle = "#f7f4ec";
      g.fillRect(0, 0, c.width, c.height);
      g.fillStyle = "#0c2529";
      const mm = c.width / 220;
      for (let i = 0; i <= 200; i++) {
        const tall = i % 10 === 0 ? 84 : i % 5 === 0 ? 60 : 38;
        g.fillRect((i + 10) * mm - 1.2, 0, i % 10 === 0 ? 3.4 : 2, tall);
      }
      g.font = "700 50px 'Instrument Sans Variable', sans-serif";
      g.textAlign = "center";
      for (let i = 0; i <= 20; i++) g.fillText(String(i), (i * 10 + 10) * mm, 142);
      g.font = "600 30px 'Instrument Sans Variable', sans-serif";
      g.fillText("cm", 10 * mm + 38, 190);
    }
    const picture = new THREE.CanvasTexture(c);
    picture.colorSpace = THREE.SRGBColorSpace;
    picture.anisotropy = 8;
    const plain = new THREE.MeshStandardNodeMaterial({ color: "#eeeae0", roughness: 0.5 });
    const top = new THREE.MeshStandardNodeMaterial({ map: picture, roughness: 0.42 });
    const m = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.024, 0.23), [plain, plain, top, plain, plain, plain]);
    // Zero sits under the tip of the nose.
    m.position.set(-1.0215 + 1.0, 0, 0.72);
    m.castShadow = m.receiveShadow = true;
    return m;
  }

  private pencil(): THREE.Object3D {
    const p = new THREE.Group();
    const part = (g: THREE.BufferGeometry, color: string, x: number, metal = 0) => {
      const m = new THREE.Mesh(g, new THREE.MeshStandardNodeMaterial({ color, roughness: metal ? 0.3 : 0.45, metalness: metal, flatShading: true }));
      m.rotation.z = Math.PI / 2;
      m.position.x = x;
      m.castShadow = true;
      p.add(m);
    };
    part(new THREE.CylinderGeometry(0.036, 0.036, 1.5, 6), "#d9480a", 0);
    part(new THREE.CylinderGeometry(0.036, 0.009, 0.16, 12), "#e6c79c", 0.83);
    part(new THREE.CylinderGeometry(0.009, 0.001, 0.035, 10), "#15191a", 0.927);
    part(new THREE.CylinderGeometry(0.037, 0.037, 0.1, 20), "#cfd4d8", -0.8, 1);
    part(new THREE.CylinderGeometry(0.034, 0.034, 0.08, 20), "#d9776a", -0.89);
    p.position.set(0.1, 0, 1.12);
    p.rotation.y = 0.1;
    return p;
  }

  private coin(): THREE.Object3D {
    const m = new THREE.Mesh(
      new THREE.CylinderGeometry(0.125, 0.125, 0.0195, 64),
      new THREE.MeshStandardNodeMaterial({ color: "#7d858b", metalness: 1, roughness: 0.32 }),
    );
    m.position.set(1.32, 0, 0.86);
    m.castShadow = true;
    return m;
  }

  set(amount: number): void {
    this.object.visible = amount > 0;
    for (const { o, y, from, turn } of this.things) {
      const t = THREE.MathUtils.clamp((amount - from) / 0.6, 0, 1);
      const e = 1 - (1 - t) ** 3;
      o.visible = t > 0;
      o.position.y = y + (1 - e) * 2.6;
      o.rotation.x = (1 - e) * turn;
    }
  }
}
