import { Color, type Node } from "three/webgpu";
import { clamp, float, Fn, mix, vec3 } from "three/tsl";
import { sample } from "@/lib/colormap";

/** Range shown by the speed colours, as a ratio to the free stream. */
const SPEED_RANGE = [0.3, 1.4] as const;

function ramp(stops: number) {
  const colors = Array.from({ length: stops }, (_, i) => sample("turbo", i / (stops - 1)));
  return Fn(([t]: [Node<"float">]) => {
    const x = clamp(t, 0, 1).mul(stops - 1);
    let out: Node<"vec3"> = vec3(...colors[0]);
    for (let i = 1; i < stops; i++) out = mix(out, vec3(...colors[i]), clamp(x.sub(i - 1), 0, 1));
    return out;
  });
}

const turbo = ramp(9);

/** Lost energy: nothing is dark, a dead wake is white hot. */
const LOSS_STOPS = ["#14061f", "#5b1a86", "#c2316b", "#ff7a2f", "#ffe9a8"] as const;
export const speedColor = (speed: Node<"float">) =>
  turbo(
    float(speed)
      .sub(SPEED_RANGE[0])
      .div(SPEED_RANGE[1] - SPEED_RANGE[0]),
  );

/**
 * Pressure: suction blue, free-stream graphite, stagnation amber. The dark middle keeps the car's
 * shape readable on a dark stage, where a white middle would wash it out.
 */
const PRESSURE_STOPS = ["#5cc4ff", "#1f5fd0", "#3c3f45", "#c23b22", "#ffc04a"] as const;

function stopsRamp(stops: readonly string[]) {
  const colors = stops.map((hex) => new Color(hex).toArray() as [number, number, number]);
  return Fn(([t]: [Node<"float">]) => {
    const x = clamp(t, 0, 1).mul(stops.length - 1);
    let out: Node<"vec3"> = vec3(...colors[0]);
    for (let i = 1; i < colors.length; i++)
      out = mix(out, vec3(...colors[i]), clamp(x.sub(i - 1), 0, 1));
    return out;
  });
}

/** Colour for lost energy, 0 none to 1 all of it. */
export const lossColor = stopsRamp(LOSS_STOPS);
/** Colour for a signed value, 0 lowest, 0.5 zero, 1 highest. */
export const signedColor = stopsRamp(PRESSURE_STOPS);

/** Linear RGB triples for values over the symmetric range [-extent, extent]. */
export function pressureColors(values: Float32Array, extent: number): Float32Array {
  const stops = PRESSURE_STOPS.map((hex) => new Color(hex).toArray());
  const out = new Float32Array(values.length * 3);
  for (let i = 0; i < values.length; i++) {
    const t = Math.min(1, Math.max(0, values[i] / extent / 2 + 0.5)) * (stops.length - 1);
    const k = Math.min(stops.length - 2, Math.floor(t));
    for (let c = 0; c < 3; c++)
      out[3 * i + c] = stops[k][c] + (stops[k + 1][c] - stops[k][c]) * (t - k);
  }
  return out;
}
