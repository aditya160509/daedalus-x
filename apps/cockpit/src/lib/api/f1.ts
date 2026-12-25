import { z } from "zod";
import { Provenance, request } from "./client";

const Session = z.object({
  session_key: z.number(),
  session_name: z.string(),
  session_type: z.string(),
  circuit_short_name: z.string(),
  country_name: z.string(),
  date: z.string(),
  year: z.number(),
});

const Lap = z.object({
  lap: z.number(),
  time: z.number(),
  sectors: z.array(z.number().nullable()),
  trap: z.number().nullable(),
  tyre: z.object({ compound: z.string(), age: z.number() }).nullable(),
});

const Driver = z.object({
  number: z.number(),
  code: z.string(),
  name: z.string(),
  team: z.string(),
  colour: z.string(),
  position: z.number().nullable(),
  best_lap: z.number().nullable(),
  best_time: z.number().nullable(),
  laps: z.array(Lap),
});

const SessionDetail = z.object({
  session_key: z.number(),
  name: z.string(),
  circuit: z.string(),
  country: z.string(),
  year: z.number(),
  date: z.string(),
  is_race: z.boolean(),
  drivers: z.array(Driver),
  weather: z.record(z.string(), z.number()).nullable(),
  provenance: Provenance,
  source: z.string(),
});
export type F1SessionDetail = z.infer<typeof SessionDetail>;

const Channel = z.array(z.number());
const Trace = z.object({
  s: Channel,
  t: Channel,
  speed: Channel,
  throttle: Channel,
  brake: Channel,
  gear: Channel,
  long_g: Channel,
  lat_g: Channel,
  lap_time: z.number(),
});

const Comparison = z.object({
  circuit: z.string(),
  traces: z.array(Trace),
  s: Channel,
  x: Channel,
  y: Channel,
  z: Channel,
  delta: z.array(Channel),
  corners: z.array(
    z.object({
      name: z.string(),
      s: z.number(),
      laps: z.array(
        z.object({
          min_speed: z.number(),
          gear: z.number(),
          brake_m: z.number().nullable(),
          full_throttle_m: z.number().nullable(),
          peak_g: z.number(),
          gained_s: z.number(),
        }),
      ),
    }),
  ),
  mini_sectors: z.object({ edges: z.array(z.number()), owner: z.array(z.number()) }),
  summary: z.array(z.record(z.string(), z.number())),
});
export type LapComparison = z.infer<typeof Comparison>;

const Race = SessionDetail.extend({
  last_lap: z.number(),
  lines: z.array(
    z.object({
      number: z.number(),
      position: z.array(z.number().nullable()),
      gap: z.array(z.number().nullable()),
      stints: z.array(
        z.object({ compound: z.string(), from: z.number(), to: z.number(), age: z.number() }),
      ),
    }),
  ),
  pit_stops: z.array(
    z.object({
      number: z.number(),
      lap: z.number(),
      lane_s: z.number().nullable(),
      stop_s: z.number().nullable(),
    }),
  ),
  control: z.array(
    z.object({ lap: z.number().nullable(), flag: z.string().nullable(), text: z.string() }),
  ),
  tyre_wear: z.object({
    fits: z.array(
      z.object({
        compound: z.string(),
        ms_per_lap: z.number(),
        ms_error: z.number(),
        laps: z.number(),
      }),
    ),
    fuel_ms_per_lap: z.number().optional(),
    note: z.string(),
  }),
});
export type F1Race = z.infer<typeof Race>;

/** A lap saved by our race game (apps/race/src/telemetry/LapRecorder.ts). */
const Driven = z.object({
  id: z.string(),
  circuitId: z.string(),
  driver: z.string(),
  lapTime: z.number(),
  savedAt: z.string(),
  s: Channel,
  t: Channel,
  speed: Channel,
  throttle: Channel,
  brake: Channel,
  gear: Channel,
});
export type DrivenLap = z.infer<typeof Driven>;

export function drivenLaps(): DrivenLap[] {
  try {
    const saved = z
      .array(Driven)
      .safeParse(JSON.parse(localStorage.getItem("veloira.laps") ?? "[]"));
    return saved.success ? saved.data : [];
  } catch {
    return [];
  }
}

export const listF1Sessions = (year: number) =>
  request(`/v1/f1/sessions?year=${year}`, z.array(Session));
export const getF1Session = (key: number) => request(`/v1/f1/sessions/${key}`, SessionDetail);
export const getF1Race = (key: number) => request(`/v1/f1/sessions/${key}/race`, Race);
export const compareLaps = (
  session_key: number,
  laps: { driver: number; lap: number }[],
  driven: DrivenLap | null,
) =>
  request("/v1/f1/compare", Comparison, {
    method: "POST",
    body: JSON.stringify({ session_key, laps, driven }),
  });
