/** Turn stored ids and CAD labels into words a judge can read. Ids stay the value; this is display only. */

const sentence = (words: string[]) => {
  const text = words
    .join(" ")
    .toLowerCase()
    .replace(/\bco2\b/g, "CO₂");
  return text.charAt(0).toUpperCase() + text.slice(1);
};

const WHEEL_SIDES = ["front", "back", "rear", "left", "right"];

/** "f1_wheel_front-right_v8" → "Front right wheel". Words from the source file name are dropped. */
export function partName(label: string, sourceFile = ""): string {
  const project = new Set(sourceFile.toLowerCase().split(/[^a-z0-9]+/));
  // "f1_axle_bush_v1_v3#2" is the second copy of one part.
  const copy = /#(\d+)$/.exec(label)?.[1];
  const words = label
    .replace(/#\d+$/, "")
    .split(/[\s_-]+/)
    .filter(
      (word) =>
        word !== "" && !/^(v?\d+|f1|proto\d*)$/i.test(word) && !project.has(word.toLowerCase()),
    );
  const sides = words.filter((word) => WHEEL_SIDES.includes(word.toLowerCase()));
  if (words[0]?.toLowerCase() === "wheel" && sides.length > 0) {
    return sentence([...sides, ...words.filter((word) => !sides.includes(word))]);
  }
  return words.length > 0 ? sentence(copy ? [...words, copy] : words) : label;
}

/** "orbit_baseline_2" → "Orbit baseline 2"; generated study ids keep a short tail. */
export function designName(id: string): string {
  const study = /^oracle_([0-9a-f]{6,})$/.exec(id);
  if (study) return `Study ${study[1].slice(0, 6)}`;
  return sentence(id.split("_").filter(Boolean));
}

const VARIABLES: Record<string, string> = {
  front_wing_aoa: "Front wing angle",
  body_taper: "Body taper",
  nose_height: "Nose height",
  rear_wing_chord: "Rear wing chord",
};

export const variableName = (name: string) => VARIABLES[name] ?? sentence(name.split("_"));

/** Rule notes from the server name internal modules; say what they are instead. */
export const plainNote = (note: string) => note.replace(/\bFORGE\b/g, "This check");

/** "deg" reads better as "°"; a missing unit stays empty. */
export const unitLabel = (unit: string) => (unit === "deg" ? "°" : unit === "1" ? "" : unit);

/** "stem-racing-india-nf-2025-26" → "STEM Racing India NF 2025-26". */
export const rulebookName = (revision: string) =>
  revision
    .replace(/^stem-racing-india-nf-/i, "STEM Racing India NF ")
    .replace(/^stem-racing-(\d{4}-\d{2})-spain$/i, "STEM Racing $1, Spain edition")
    .replace(/^(?!STEM Racing)(.)/, (first) => first.toUpperCase());
