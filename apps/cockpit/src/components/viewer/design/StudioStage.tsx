"use client";

import {
  ContactShadows,
  Environment,
  Grid,
  Lightformer,
  MeshReflectorMaterial,
} from "@react-three/drei";
import { useMemo } from "react";
import {
  ENGINEERING_BACKGROUND,
  FLOOR_RESOLUTION,
  STUDIO_AMBIENT,
  STUDIO_BACKGROUND,
  STUDIO_LIGHTFORMERS,
} from "./studio";
import type { Frame, ViewMode } from "./types";

/**
 * Studio mode: softbox environment, accumulated contact shadow and a low-strength reflective
 * floor. Engineering mode: neutral lights and a measurement grid. No HDR download in either.
 */
export function StudioStage({
  mode,
  frame,
  floorY,
  maxDim,
}: {
  mode: ViewMode;
  frame: Frame;
  floorY: number;
  maxDim: number;
}) {
  const [cx, , cz] = frame.center;
  const cell = useMemo(() => niceStep(maxDim / 10), [maxDim]);

  if (mode === "engineering") {
    return (
      <>
        <hemisphereLight args={["#dfe8f2", "#151a20", 0.9]} />
        <directionalLight position={[5, 8, 5]} intensity={1.6} />
        <directionalLight position={[-6, 3, -4]} intensity={0.6} color="#9ec9ff" />
        <Grid
          position={[cx, floorY - 1e-4, cz]}
          args={[100, 100]}
          cellSize={cell}
          sectionSize={cell * 5}
          cellColor="#1c1c1e"
          sectionColor="#2c2c2f"
          fadeDistance={maxDim * 9}
          infiniteGrid
        />
        <color attach="background" args={[ENGINEERING_BACKGROUND]} />
      </>
    );
  }

  return (
    <>
      <color attach="background" args={[STUDIO_BACKGROUND]} />
      <Environment resolution={256}>
        {STUDIO_LIGHTFORMERS.map((light) => (
          <Lightformer
            key={`${light.position.join(",")}-${light.intensity}`}
            form={light.form}
            intensity={light.intensity}
            position={light.position}
            rotation={light.rotation}
            scale={light.scale}
            color={light.colour}
          />
        ))}
      </Environment>
      <hemisphereLight args={["#e8eef4", "#111418", STUDIO_AMBIENT]} />
      <fog attach="fog" args={[STUDIO_BACKGROUND, maxDim * 2.6, maxDim * 7]} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[cx, floorY - 0.0006, cz]}>
        <circleGeometry args={[maxDim * 12, 64]} />
        <MeshReflectorMaterial
          resolution={FLOOR_RESOLUTION}
          blur={[220, 90]}
          mixBlur={1}
          mixStrength={1.4}
          roughness={0.8}
          depthScale={1.1}
          minDepthThreshold={0.4}
          maxDepthThreshold={1.4}
          color="#1a1b1d"
          metalness={0.2}
          mirror={0.4}
        />
      </mesh>
      {/* drei's accumulated shadows put the file's own materials back over the studio paint. */}
      <ContactShadows
        position={[cx, floorY + 0.0002, cz]}
        scale={maxDim * 2.2}
        far={maxDim * 0.35}
        blur={1.6}
        opacity={0.85}
        resolution={512}
      />
    </>
  );
}

function niceStep(raw: number): number {
  if (!(raw > 0)) return 1;
  const p = 10 ** Math.floor(Math.log10(raw));
  const f = raw / p;
  return (f < 2 ? 1 : f < 5 ? 2 : 5) * p;
}
