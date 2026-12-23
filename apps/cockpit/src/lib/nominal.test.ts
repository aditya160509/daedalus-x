import { describe, expect, it } from "vitest";
import { toNominalInputs } from "./nominal";

const nominal = {
  race: {
    mass_kg: 0.055,
    track_length_m: 20,
    thrust: { t_s: [0, 1], force_n: [1, 0], source: "assumed curve" },
    cda_m2: 0.0015,
    crr: 0.02,
    tether_force_n: 0,
    rotating_mass_kg: 0,
    rho_kg_m3: 1.204,
  },
  time_s: 0.995,
  reaction_mean_s: 0.25,
  reaction_sd_s: 0.03,
  assumptions: [],
};

describe("nominal race inputs", () => {
  it("converts to grams and cm² without float noise", () => {
    const { car } = toNominalInputs(nominal);
    expect(car).toMatchObject({ massG: 55, cdaCm2: 15, trackM: 20, crr: 0.02, rho: 1.204 });
  });

  it("uses the editable thrust shape when the server sends it, else the curve", () => {
    const shape = { peak_n: 20, rise_s: 0.02, decay_tau_s: 0.06, burn_s: 0.4 };
    expect(toNominalInputs({ ...nominal, thrust_estimate: shape }).thrust).toEqual({
      kind: "estimate",
      params: { peakN: 20, riseS: 0.02, decayTauS: 0.06, burnS: 0.4 },
    });
    expect(toNominalInputs(nominal).thrust).toMatchObject({
      kind: "file",
      provenance: "estimated",
    });
  });
});
