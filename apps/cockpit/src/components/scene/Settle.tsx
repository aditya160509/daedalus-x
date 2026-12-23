"use client";

import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useRef } from "react";

// Long enough for the camera tweens, exploded parts and accumulated shadows to finish.
const SETTLE_MS = 2500;

/**
 * Lets a `frameloop="demand"` canvas draw while something moves and then stop, so a still scene
 * costs no GPU. `watch` is whatever the scene shows; a change restarts drawing.
 */
export function Settle({ watch, active = false }: { watch: unknown; active?: boolean }) {
  const invalidate = useThree((s) => s.invalidate);
  const until = useRef(0);
  useEffect(() => {
    until.current = performance.now() + SETTLE_MS;
    invalidate();
    // `watch` and `active` are read only as change signals.
    // oxlint-disable-next-line react/exhaustive-effect-dependencies
  }, [active, invalidate, watch]);
  useFrame(() => {
    if (active || performance.now() < until.current) invalidate();
  });
  return null;
}
