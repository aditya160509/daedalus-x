import * as THREE from "three/webgpu";

export interface Softbox {
  position: [number, number, number];
  size: [number, number];
  intensity: number;
  color?: string;
}

/** Reflections from a handful of soft boxes, baked once. No image download, works offline. */
export function studioEnvironment(
  renderer: THREE.WebGPURenderer,
  boxes: readonly Softbox[],
  ambient = 0.03,
): THREE.Texture {
  const room = new THREE.Scene();
  room.background = new THREE.Color(ambient, ambient, ambient);
  const made: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>[] = [];
  for (const box of boxes) {
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(...box.size),
      new THREE.MeshBasicMaterial({
        color: new THREE.Color(box.color ?? "#ffffff").multiplyScalar(box.intensity),
        side: THREE.DoubleSide,
      }),
    );
    mesh.position.set(...box.position);
    mesh.lookAt(0, 0, 0);
    room.add(mesh);
    made.push(mesh);
  }
  const generator = new THREE.PMREMGenerator(renderer);
  const target = generator.fromScene(room, 0.02);
  generator.dispose();
  for (const mesh of made) {
    mesh.geometry.dispose();
    mesh.material.dispose();
  }
  return target.texture;
}
