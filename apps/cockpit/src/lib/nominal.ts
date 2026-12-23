import { useQuery } from "@tanstack/react-query";
import type { CarParamsUi, ThrustSource } from "@/app/race/raceInputsState";
import { getNominalRace, type NominalRace } from "@/lib/api/race";

export interface NominalInputs {
  car: CarParamsUi;
  thrust: ThrustSource;
  reactionMeanS: number;
  reactionSdS: number;
  timeS: number | null;
}

const round = (value: number) => Number(value.toPrecision(6));

/** API units to the units the inputs use (grams, cm²). */
export function toNominalInputs({ race, thrust_estimate, ...rest }: NominalRace): NominalInputs {
  return {
    car: {
      massG: round(race.mass_kg * 1000),
      trackM: race.track_length_m,
      cdaCm2: round(race.cda_m2 * 1e4),
      crr: race.crr,
      rho: race.rho_kg_m3,
      tetherN: race.tether_force_n,
    },
    // An older server sends only the curve; it still works, it just cannot be edited as a shape.
    thrust: thrust_estimate
      ? {
          kind: "estimate",
          params: {
            peakN: thrust_estimate.peak_n,
            riseS: thrust_estimate.rise_s,
            decayTauS: thrust_estimate.decay_tau_s,
            burnS: thrust_estimate.burn_s,
          },
        }
      : {
          kind: "file",
          name: race.thrust.source,
          provenance: "estimated",
          trace: { t_s: race.thrust.t_s, force_n: race.thrust.force_n },
        },
    reactionMeanS: rest.reaction_mean_s,
    reactionSdS: rest.reaction_sd_s,
    timeS: rest.time_s,
  };
}

/** Default race inputs from the server, the same ones every model there uses. */
export function useNominalRace() {
  return useQuery({
    queryKey: ["race-nominal"],
    queryFn: getNominalRace,
    select: toNominalInputs,
    staleTime: Infinity,
  });
}
