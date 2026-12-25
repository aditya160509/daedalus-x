import { type RaceSimulation } from "@/lib/api/race";

export const channelOf = (sim: RaceSimulation, name: string): number[] =>
  sim.channels.find((c) => c.name === name)?.values ?? [];
