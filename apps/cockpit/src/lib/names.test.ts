import { describe, expect, it } from "vitest";
import { designName, partName, rulebookName, variableName } from "./names";

describe("display names", () => {
  it("cleans CAD part labels", () => {
    const source = "Sputnik_Assembly.step";
    expect(partName("Front_Wing-Sputnik_v58", source)).toBe("Front wing");
    expect(partName("Main_Body_-_Sputnik_proto_3_v43", source)).toBe("Main body");
    expect(partName("Rear_Wing-Sputnik_proto2_v19", source)).toBe("Rear wing");
    expect(partName("f1_wheel_front-right_v8", source)).toBe("Front right wheel");
    expect(partName("f1_axle_bush_v1_v3", source)).toBe("Axle bush");
    expect(partName("CO2_Cartridge_v1_v1", source)).toBe("CO₂ cartridge");
    expect(partName("v12")).toBe("v12");
  });

  it("cleans design, variable and rulebook ids", () => {
    expect(designName("orbit_baseline_2")).toBe("Orbit baseline 2");
    expect(designName("oracle_ab12cd34ef567890")).toBe("Study ab12cd");
    expect(variableName("front_wing_aoa")).toBe("Front wing angle");
    expect(variableName("wheel_width")).toBe("Wheel width");
    expect(rulebookName("stem-racing-india-nf-2025-26")).toBe("STEM Racing India NF 2025-26");
  });
});
