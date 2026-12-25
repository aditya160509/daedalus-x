import * as THREE from "three/webgpu";

const PX = 64; // text height on the texture; the sprite is scaled to metres

/** Text that always faces the camera and is drawn over the car. `size` is its height in metres. */
export function label(text: string, size: number, colour: string): THREE.Sprite {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  const font = `500 ${PX}px ${getComputedStyle(document.body).fontFamily}`;
  if (ctx) ctx.font = font;
  canvas.width = Math.ceil((ctx?.measureText(text).width ?? PX * 4) + PX * 0.6);
  canvas.height = Math.ceil(PX * 1.5);
  if (ctx) {
    ctx.fillStyle = "rgba(10,10,12,0.78)";
    ctx.beginPath();
    ctx.roundRect(0, 0, canvas.width, canvas.height, PX * 0.25);
    ctx.fill();
    ctx.font = font; // sizing the canvas reset it
    ctx.fillStyle = colour;
    ctx.textBaseline = "middle";
    ctx.fillText(text, PX * 0.3, canvas.height / 2);
  }
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.minFilter = THREE.LinearFilter;
  const sprite = new THREE.Sprite(
    new THREE.SpriteNodeMaterial({ map, transparent: true, depthTest: false, depthWrite: false }),
  );
  const height = size * 1.3;
  sprite.scale.set((height * canvas.width) / canvas.height, height, 1);
  sprite.renderOrder = 20;
  return sprite;
}
