/**
 * Scanned normals and roughness of real surfaces (Poly Haven, CC0), packed by LibreCorsa's
 * scripts/webgpu/pack_surface_detail.py: red and green hold the normal, blue the roughness.
 */
import * as THREE from 'three';

export interface Scan {
  normal: THREE.CanvasTexture;
  rough: THREE.CanvasTexture;
}

const asTexture = (canvas: HTMLCanvasElement): THREE.CanvasTexture => {
  const t = new THREE.CanvasTexture(canvas);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 16;
  return t;
};

/** Null when the file is missing: the surface then keeps its generated maps. */
export const loadScan = async (kind: 'asphalt' | 'gravel' | 'grass' | 'concrete', roughness: number): Promise<Scan | null> => {
  try {
    const image = new Image();
    image.src = `surface/${kind}-nr.jpg`;
    await image.decode();
    const make = (): [HTMLCanvasElement, CanvasRenderingContext2D] => {
      const c = document.createElement('canvas');
      c.width = image.width;
      c.height = image.height;
      return [c, c.getContext('2d', { willReadFrequently: true }) as CanvasRenderingContext2D];
    };
    const [normal, nctx] = make();
    const [rough, rctx] = make();
    nctx.drawImage(image, 0, 0);
    const n = nctx.getImageData(0, 0, image.width, image.height);
    const r = rctx.createImageData(image.width, image.height);
    for (let i = 0; i < n.data.length; i += 4) {
      const x = n.data[i] / 127.5 - 1;
      const y = n.data[i + 1] / 127.5 - 1;
      const v = 255 * Math.min(1, Math.max(0, roughness + (n.data[i + 2] / 255 - 0.5) * 0.25));
      r.data[i] = r.data[i + 1] = r.data[i + 2] = v;
      r.data[i + 3] = 255;
      n.data[i + 2] = 127.5 + 127.5 * Math.sqrt(Math.max(0, 1 - x * x - y * y));
    }
    nctx.putImageData(n, 0, 0);
    rctx.putImageData(r, 0, 0);
    return { normal: asTexture(normal), rough: asTexture(rough) };
  } catch {
    return null;
  }
};
