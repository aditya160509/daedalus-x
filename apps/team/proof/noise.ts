/** Sounds of the proof: two CC0 recordings (see public/sound/CREDITS.md), the rest is made here. Nothing plays before the first touch. */
import burst from "../public/sound/burst.mp3?inline";
import type { Run } from "./race.ts";
import { where, along } from "./race.ts";
export class Noise {
  private c: AudioContext | null = null; private out!: GainNode; private hiss!: AudioBuffer; private shot: AudioBuffer | null = null; private liquid: { g: GainNode; f: BiquadFilterNode; o: OscillatorNode[] } | null = null; private gas: GainNode | null = null; private scratched = 0;
  wake() {
    if (this.c) { void this.c.resume(); return; } const c = (this.c = new AudioContext()); this.out = c.createGain(); this.out.gain.value = 0.8; const z = c.createDynamicsCompressor(); this.out.connect(z).connect(c.destination);
    this.hiss = c.createBuffer(1, c.sampleRate * 2, c.sampleRate); const d = this.hiss.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    fetch(burst).then((r) => r.arrayBuffer()).then((b) => c.decodeAudioData(b)).then((b) => (this.shot = b)).catch(() => {});
  }
  private wind(f: number, q: number, type: BiquadFilterType = "bandpass") { const c = this.c!, s = c.createBufferSource(), b = c.createBiquadFilter(), g = c.createGain(); s.buffer = this.hiss; s.loop = true; b.type = type; b.frequency.value = f; b.Q.value = q; g.gain.value = 0; s.connect(b).connect(g).connect(this.out); s.start(0, Math.random()); return { s, b, g }; }
  tick() { const c = this.c; if (!c) return; const t = c.currentTime, { s, g } = this.wind(1900, 5); g.gain.setValueAtTime(0.9, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.07); s.stop(t + 0.1); }
  scratch() { const c = this.c; if (!c || c.currentTime - this.scratched < 0.05) return; const t = (this.scratched = c.currentTime), { s, g } = this.wind(3400 + Math.random() * 900, 1.2); g.gain.setValueAtTime(0.05, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.09); s.stop(t + 0.12); }
  launch(run: Run) { /* the gas leaves; car and sound go away from us: lower and quieter with the distance */
    const c = this.c; if (!c) return; const t = c.currentTime; if (this.shot) { const s = c.createBufferSource(); s.buffer = this.shot; s.connect(this.out); s.start(); }
    const { s, b, g } = this.wind(5200, 0.5), n = 24, loud = new Float32Array(n), tone = new Float32Array(n); for (let i = 0; i < n; i++) { const x = where(run, (i / (n - 1)) * run.time), v = along(run.v, x); loud[i] = (0.25 + along(run.push, x) / 7) / (1 + x * 0.42); tone[i] = (5200 / (1 + v / 343)) * (1 - 0.5 * (x / 20)); }
    loud[n - 1] = 0; g.gain.setValueCurveAtTime(loud, t, run.time); b.frequency.setValueCurveAtTime(tone, t, run.time); s.stop(t + run.time + 0.05); this.gas = g;
  }
  stop() { this.tick(); this.gas = null; }
  pour(on: boolean) {
    const c = this.c; if (!c) return; const t = c.currentTime;
    if (on && !this.liquid) { const g = c.createGain(), f = c.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = 300; f.Q.value = 2; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.34, t + 0.8); f.connect(g).connect(this.out); const o = [1, 1.5, 2.005].map((k) => { const s = c.createOscillator(); s.type = "sawtooth"; s.frequency.value = 55 * k; (s as unknown as { k: number }).k = k; const a = c.createGain(); a.gain.value = 0.22 / k; s.connect(a).connect(f); s.start(); return s; }); const w = this.wind(420, 0.7); w.g.gain.value = 0.5; w.g.disconnect(); w.g.connect(f); this.liquid = { g, f, o }; }
    if (!on && this.liquid) { const { g, o } = this.liquid; g.gain.cancelScheduledValues(t); g.gain.setTargetAtTime(0, t, 0.7); o.forEach((s) => s.stop(t + 5)); this.liquid = null; }
  }
  pitch(v: number) { const c = this.c, l = this.liquid; if (!c || !l) return; const k = 1 + (v / 23) * 1.0; l.o.forEach((s) => s.frequency.setTargetAtTime(55 * k * (s as unknown as { k: number }).k, c.currentTime, 0.08)); l.f.frequency.setTargetAtTime(220 + (v / 23) ** 2 * 900, c.currentTime, 0.1); }
}
