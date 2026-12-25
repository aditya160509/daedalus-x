/**
 * Records the player's laps by distance and leaves them in localStorage, where the app's F1 telemetry page
 * lays them over the real driver's lap of the same circuit.
 */
import { events } from '../core/events';
import type { World } from '../core/types';

export const LAPS_KEY = 'veloira.laps';
const EVERY_M = 5;
const KEEP = 12;
const G = 9.81;

export interface RecordedLap {
  id: string;
  circuitId: string;
  driver: string;
  lapTime: number;
  savedAt: string;
  /** Channels sampled every 5 m or so along the centreline. */
  s: number[];
  t: number[];
  speed: number[];
  throttle: number[];
  brake: number[];
  gear: number[];
  steer: number[];
  latG: number[];
  longG: number[];
  offset: number[];
}

type Channels = Omit<RecordedLap, 'id' | 'circuitId' | 'driver' | 'lapTime' | 'savedAt'>;

const empty = (): Channels => ({ s: [], t: [], speed: [], throttle: [], brake: [], gear: [], steer: [], latG: [], longG: [], offset: [] });
const round = (v: number, digits: number): number => {
  const k = 10 ** digits;
  return Math.round(v * k) / k;
};

export class LapRecorder {
  private lap = empty();
  private started = 0;
  private lastS = Infinity;
  private readonly off: () => void;

  constructor(private readonly world: World) {
    this.off = events.on('race:lap', ({ carId, time }) => {
      if (carId === world.playerCarId) this.finish(time);
    });
  }

  /** Call once per physics step. */
  step(): void {
    const car = this.world.cars[this.world.playerCarId];
    if (!car) return;
    const s = car.track.s;
    if (this.lastS === Infinity || Math.abs(s - this.lastS) > 200) {
      // First step, over the line, or moved back onto the track: start again from here.
      this.lap = empty();
      this.started = this.world.time;
      this.lastS = s;
    } else if (s - this.lastS < EVERY_M) return;
    this.lastS = s;
    const l = this.lap;
    l.s.push(round(s, 1));
    l.t.push(round(this.world.time - this.started, 3));
    l.speed.push(round(car.speed * 3.6, 1));
    l.throttle.push(round(car.engine.throttle * 100, 0));
    l.brake.push(round(car.engine.brake * 100, 0));
    l.gear.push(car.engine.gear);
    l.steer.push(round(car.engine.steer, 3));
    l.latG.push(round(car.localAccel.x / G, 2));
    l.longG.push(round(car.localAccel.z / G, 2));
    l.offset.push(round(car.track.lateral, 2));
  }

  private finish(time: number): void {
    const lap = this.lap;
    this.lastS = Infinity;
    const whole = lap.s.length > 1 && lap.s[0] < 60 && lap.s[lap.s.length - 1] > this.world.track.length - 60;
    if (!whole || !(time > 20)) return;
    const driver = this.world.driverById[this.world.cars[this.world.playerCarId].driverId];
    const saved: RecordedLap = {
      id: `${Date.now()}`,
      circuitId: this.world.trackDef.id,
      driver: driver?.name ?? 'You',
      lapTime: round(time, 3),
      savedAt: new Date().toISOString(),
      ...lap,
    };
    try {
      const old = JSON.parse(localStorage.getItem(LAPS_KEY) ?? '[]') as RecordedLap[];
      localStorage.setItem(LAPS_KEY, JSON.stringify([saved, ...old].slice(0, KEEP)));
    } catch {
      return; // private window or full storage: the race goes on without saving
    }
    if (window.parent !== window) window.parent.postMessage({ type: 'veloira:lap', id: saved.id }, window.location.origin);
  }

  dispose(): void {
    this.off();
  }
}
