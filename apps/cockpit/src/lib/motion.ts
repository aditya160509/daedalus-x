"use client";

import { useMediaQuery } from "./useMediaQuery";

/** True when the operating system asks for reduced motion; animations must pause. */
export function useReducedMotion(): boolean {
  return useMediaQuery("(prefers-reduced-motion: reduce)");
}
