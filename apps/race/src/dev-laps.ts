/**
 * Races AI cars round real circuits with the real physics and no screen, and prints how it went.
 *   npx vite build --ssr src/dev-laps.ts --outDir node_modules/.laps && node node_modules/.laps/dev-laps.js [circuit ids]
 */
import { PHYSICS_DT } from './core/constants';
import { RacingLine } from './ai/RacingLine';
import { AIDrivers } from './ai/AIDrivers';
import { makeSession, AI_ASSISTS } from './physics/bench';
import { REAL_CIRCUITS } from './track/real';
import { CIRCUITS } from './track/circuits';
import { CORE_CIRCUITS } from './core/circuits';

declare const process: { argv: string[] };
const wanted = process.argv.slice(2);
for (const def of [...REAL_CIRCUITS, ...CORE_CIRCUITS, ...CIRCUITS].filter((c) => wanted.includes(c.id))) {
  const { world, physics, cars } = makeSession(def, 3, { ...AI_ASSISTS, ersAssist: true, drsAssist: true }, 'qualifying');
  world.race.phase = 'racing';
  const ai = new AIDrivers();
  const ids = cars.map((c) => c.id);
  world.racingLine = ai.createSession(world, ids);
  cars.forEach((c, i) => physics.resetCar(c.id, world.track.wrapS(-250 - i * 400)));
  const ideal = new RacingLine(world.track).lapTime(1);
  const laps: number[][] = cars.map(() => []);
  const from = cars.map(() => -1);
  const was = cars.map((c) => c.track.s);
  let off = 0;
  let rescues = 0;
  const slowFor = cars.map(() => 0);
  let hits = 0;
  const where = new Map<string, number>();
  for (let t = 0; t < def.referenceLapTime * 2.7; t += PHYSICS_DT) {
    world.time = t;
    ai.update(world, PHYSICS_DT);
    for (const id of ids) physics.setInput(id, ai.getInput(id));
    physics.step(world, PHYSICS_DT);
    for (const c of cars) {
      if (c.track.wheelsOff === 4) off += PHYSICS_DT;
      // The game puts a stuck car back on the road; do the same, and count it.
      slowFor[c.id] = c.speedAbs < 3 ? slowFor[c.id] + PHYSICS_DT : 0;
      if (slowFor[c.id] > 4) {
        rescues++;
        slowFor[c.id] = 0;
        from[c.id] = -1;
        physics.resetCar(c.id, c.track.s);
      }
      if (c.collision.active && c.collision.withCar < 0) {
        hits++;
        const at = `${Math.round(c.track.s / 20) * 20}${c.track.lateral > 0 ? 'L' : 'R'}${Math.abs(c.track.lateral).toFixed(0)}`;
        where.set(at, (where.get(at) ?? 0) + 1);
      }
      if (was[c.id] > world.track.length * 0.9 && c.track.s < world.track.length * 0.1) {
        if (from[c.id] >= 0 && t - from[c.id] > 30) laps[c.id].push(t - from[c.id]);
        from[c.id] = t;
      }
      was[c.id] = c.track.s;
    }
  }
  const best = Math.min(...laps.flat());
  const ok = laps.every((l) => l.length > 0) && rescues === 0 && off < 8;
  console.log(`${ok ? 'ok  ' : 'BAD '} ${def.id.padEnd(12)} ${world.track.length.toFixed(0)} m  best ${best.toFixed(1)} s (ideal ${ideal.toFixed(1)}, real ${def.referenceLapTime.toFixed(1)})  off track ${off.toFixed(1)} s  wall hits ${hits}  rescues ${rescues}  laps ${laps.map((l) => l.length).join('/')}${ok ? '' : `  at ${[...where].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([k, n]) => `${k}:${n}`).join(' ')}`}`);
}
