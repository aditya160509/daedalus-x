/** Our own car's body, scaled up from its CAD by racing/car.py. */
import type * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export const OWN_TEAM = 'veloira';

let loading: Promise<THREE.Object3D | null> | null = null;

/** Null when the file cannot be read: the team then races the generated car. */
export const garudaBody = (): Promise<THREE.Object3D | null> =>
  (loading ??= new GLTFLoader()
    .loadAsync('garuda.glb')
    .then((file) => file.scene)
    .catch((error: unknown) => {
      console.warn('Garuda body not loaded', error);
      return null;
    }));
