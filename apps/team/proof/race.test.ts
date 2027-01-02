import { readFileSync } from "node:fs";
import { EXAMPLE as A, race } from "./race.ts";
const gas = JSON.parse(readFileSync(new URL("./gas.json", import.meta.url), "utf8")), r = race(gas, A), ms = (c: object) => (race(gas, { ...A, ...c }).time - r.time) * 1e3;
const near = (name: string, is: number, paper: number, by: number) => { const ok = Math.abs(is - paper) <= by; console.log(ok ? "ok  " : "BAD ", name, is.toFixed(3), "paper", paper); if (!ok) process.exitCode = 1; };
near("finish, s", r.time, 1.1936, 0.002); near("top, m/s", r.top, 22.67, 0.05); near("top at, m", r.topAt, 6.57, 0.05); near("end, m/s", r.end, 15.41, 0.05); near("liquid gone, m", r.dry, 2.67, 0.1);
near("drag +10 %, ms", ms({ drag: A.drag * 1.1 }), 28.76, 0.3); near("drag -10 %, ms", ms({ drag: A.drag * 0.9 }), -27.63, 0.3);
near("turning +10 %, ms", ms({ turning: 6.215 }), 5.1, 0.2); near("1 g more, ms", ms({ mass: A.mass + 1 }), 9.11, 0.2); near("rolling +10 %, ms", ms({ grade: 2.475 }), 0.67, 0.1);
