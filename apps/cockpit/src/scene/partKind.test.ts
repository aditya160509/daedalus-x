import { expect, test } from "vitest";
import { partKind } from "./partKind";

test("every Garuda part gets its own material", () => {
  const kinds = [
    ["body/Body__Model_Block_", "body"],
    ["front_wing/Nose_module_-_nose_cone_+_front_wing__PA12_", "wing"],
    ["body/Halo__official_", "halo"],
    ["body/Helmet__official,_push_fit_", "helmet"],
    ["body/Tether_guide_front__PA12_", "nylon"],
    ["body/Tungsten_ballast_5_24_g", "dense"],
    ["wheels/Axle_carrier_tube_front__PA12_", "nylon"],
    ["wheels/Axle_front__3_mm_", "metal"],
    ["wheels/Bearing_MR63ZZ_hybrid_3x6x2_5_#1", "metal"],
    ["wheels/Wheel_front_left", "tyre"],
    ["wheels_front", "tyre"],
  ] as const;
  for (const [name, kind] of kinds) expect(partKind(name)).toBe(kind);
});
