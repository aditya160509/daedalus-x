"use client";

import { ContactShadows, Environment, Grid, Lightformer } from "@react-three/drei";
import { useMemo } from "react";
import { Color } from "three";
import { ENGINEERING_BACKGROUND, STUDIO_BACKGROUND, STUDIO_LIGHTFORMERS } from "./studio";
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
  const pool = useMemo(() => ({ uGlow: { value: new Color("#8d97a3") } }), []);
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
      <Environment resolution={512}>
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
      {/* The key light gives real shadows from part to part; the strips above only reflect. */}
      <directionalLight
        castShadow
        position={[cx + maxDim * 0.6, floorY + maxDim * 2, cz + maxDim * 0.9]}
        target-position={frame.center}
        intensity={1.5}
        shadow-mapSize={[2048, 2048]}
        shadow-radius={5}
        shadow-bias={-0.0004}
        shadow-normalBias={maxDim * 0.003}
        shadow-camera-left={-maxDim}
        shadow-camera-right={maxDim}
        shadow-camera-top={maxDim}
        shadow-camera-bottom={-maxDim}
        shadow-camera-near={maxDim * 0.5}
        shadow-camera-far={maxDim * 5}
      />
      {/* A pool of light that fades into the backdrop, so there is no horizon and no ghost image. */}
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[cx, floorY - 0.0004, cz]}
        raycast={() => null}
      >
        <circleGeometry args={[maxDim * 5, 96]} />
        <shaderMaterial
          transparent
          depthWrite={false}
          uniforms={pool}
          vertexShader="varying vec2 vAt; void main(){ vAt = uv * 2.0 - 1.0; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"
          fragmentShader="varying vec2 vAt; uniform vec3 uGlow; void main(){ float r = length(vAt); float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453); gl_FragColor = vec4(uGlow, 0.42 * pow(smoothstep(1.0, 0.0, r), 2.2) + (grain - 0.5) * 0.008); }"
        />
      </mesh>
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[cx, floorY - 0.0002, cz]}
        receiveShadow
        raycast={() => null}
      >
        <planeGeometry args={[maxDim * 4, maxDim * 4]} />
        <shadowMaterial transparent opacity={0.55} depthWrite={false} />
      </mesh>
      {/* drei's accumulated shadows put the file's own materials back over the studio paint. */}
      <ContactShadows
        position={[cx, floorY + 0.0002, cz]}
        scale={maxDim * 1.8}
        far={maxDim * 0.3}
        blur={1.1}
        opacity={0.95}
        resolution={1024}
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
